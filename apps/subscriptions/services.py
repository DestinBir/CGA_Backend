import calendar
import logging
from datetime import timedelta
from decimal import Decimal

from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from apps.accounting.services import rate_for, to_base

from .models import Subscription, SubscriptionEvent, SubscriptionInvoice, SubscriptionPayment

logger = logging.getLogger(__name__)
GRACE_DAYS = 15


def add_months(day, months):
    index = day.month - 1 + months
    year, month = day.year + index // 12, index % 12 + 1
    return day.replace(year=year, month=month, day=min(day.day, calendar.monthrange(year, month)[1]))


def log(subscription, summary, user=None):
    SubscriptionEvent.objects.create(subscription=subscription, summary=summary[:255], actor=user)


def _set_period(subscription, start):
    """Periods follow the start date, so the 31st does not drift to the 28th."""
    subscription.period_start = start
    if subscription.plan.billing_model == 'one_time':
        subscription.period_end = start
        return
    step, months = subscription.plan.interval_months, 0
    anchor = subscription.start_date
    while add_months(anchor, months) <= start:
        months += step
    subscription.period_end = add_months(anchor, months) - timedelta(days=1)


@transaction.atomic
def activate(subscription, user):
    if subscription.unit_price is None:
        subscription.unit_price = subscription.plan.price
    trial = subscription.plan.trial_days
    if subscription.status == 'draft' and trial:
        subscription.status = 'trial'
        subscription.period_start = subscription.start_date
        subscription.period_end = subscription.start_date + timedelta(days=trial - 1)
        subscription.save()
        log(subscription, f"Essai de {trial} jours jusqu'au {subscription.period_end:%d/%m/%Y}", user)
        return "Période d'essai commencée."
    if subscription.status == 'trial':
        subscription.start_date = max(subscription.period_end + timedelta(days=1), timezone.localdate())
    subscription.status = 'active'
    _set_period(subscription, subscription.start_date)
    subscription.save()
    log(subscription, f'Activé jusqu’au {subscription.period_end:%d/%m/%Y}', user)
    if subscription.plan.billing_model != 'usage':       # consumption is billed when the period ends
        issue_invoice(subscription, user)
    return 'Abonnement activé.'


@transaction.atomic
def issue_invoice(subscription, user=None, start=None, end=None):
    # MariaDB ignores the conditional unique constraint: this lock keeps one invoice per period there.
    Subscription.objects.select_for_update().get(pk=subscription.pk)
    start, end = start or subscription.period_start, end or subscription.period_end
    existing = subscription.invoices.filter(period_start=start).exclude(status='cancelled').first()
    if existing:
        return existing
    usage = subscription.usage.filter(billed_in=None, date__lte=end)
    total = sum(usage.values_list('quantity', flat=True), Decimal('0'))
    amount = subscription.amount_for(total)
    today = timezone.localdate()
    from apps.accounting.models import Sequence
    key = f'ABO-{today.year}'
    Sequence.objects.get_or_create(key=key)
    sequence = Sequence.objects.select_for_update().get(key=key)
    sequence.value += 1
    sequence.save()
    invoice = SubscriptionInvoice.objects.create(
        subscription=subscription, number=f'{key}-{sequence.value:05d}', period_start=start, period_end=end, amount=amount,
        currency=subscription.plan.currency, issued_on=today, due_date=today + timedelta(days=subscription.plan.payment_days),
        created_by=user, status='open' if amount else 'paid')
    usage.update(billed_in=invoice)
    if amount and subscription.plan.product.in_cga_books:
        invoice.finance_invoice = _finance_invoice(invoice, user)
        invoice.save()
    log(subscription, f'Facture {invoice.number} : {amount} {invoice.currency}', user)
    return invoice


def _finance_invoice(invoice, user):
    """CGA's own products are billed by CGA; other entities never reach its books."""
    from apps.finance.models import Invoice, InvoiceLineItem
    subscription = invoice.subscription
    amount = to_base(invoice.amount, invoice.currency, invoice.issued_on)
    record = Invoice.objects.create(
        client=subscription.customer.client, amount=amount, status='sent', issue_date=invoice.issued_on,
        due_date=invoice.due_date, revenue_account_code='7061', created_by=user,
        notes=f'Abonnement {subscription} — {invoice.number}'
              + (f' ({invoice.amount} {invoice.currency})' if invoice.currency != 'USD' else ''))
    InvoiceLineItem.objects.create(
        invoice=record, quantity=1, unit_price=amount,
        libelle=f'{subscription.plan} du {invoice.period_start:%d/%m/%Y} au {invoice.period_end:%d/%m/%Y}'[:255])
    return record


@transaction.atomic
def record_payment(invoice, user, amount, method, date, reference=''):
    invoice = SubscriptionInvoice.objects.select_for_update().get(pk=invoice.pk)
    if invoice.status not in ('open', 'partial'):
        raise ValidationError('Cette facture n’attend pas de paiement.')
    if not 0 < amount <= invoice.outstanding:
        raise ValidationError(f'Le reste dû est de {invoice.outstanding} {invoice.currency}.')
    payment = SubscriptionPayment.objects.create(invoice=invoice, amount=amount, method=method, date=date,
                                                 reference=reference, created_by=user)
    settled = invoice.outstanding <= 0
    if invoice.finance_invoice_id:
        from apps.finance.models import Payment
        due = invoice.finance_invoice.outstanding_amount
        entry = Payment(client=invoice.subscription.customer.client, invoice=invoice.finance_invoice, payment_method=method,
                        payment_date=date, reference=reference or invoice.number, recorded_by=user)
        if invoice.currency == 'USD':
            entry.amount = amount
        else:       # valued at the invoice's own rate, so a full payment closes the invoice
            entry.original_currency, entry.original_amount = invoice.currency, amount
            entry.exchange_rate = rate_for(invoice.currency, date)
            entry.amount = due if settled else min(to_base(amount, invoice.currency, invoice.issued_on), due)
        entry.save()
        payment.finance_payment = entry
        payment.save()
    invoice.status = 'paid' if settled else 'partial'
    invoice.save()
    subscription = invoice.subscription
    log(subscription, f'Paiement de {amount} {invoice.currency} sur {invoice.number}', user)
    late = subscription.invoices.filter(status__in=('open', 'partial'), due_date__lt=timezone.localdate()).exists()
    if subscription.status in ('past_due', 'suspended') and not late:
        subscription.status = 'active'
        subscription.save()
        log(subscription, 'Régularisé, abonnement de nouveau actif', user)
    return f'Paiement enregistré, reste {invoice.outstanding} {invoice.currency}.'


@transaction.atomic
def cancel_invoice(invoice, user, reason):
    if invoice.payments.exists():
        raise ValidationError('Une facture déjà encaissée ne s’annule pas.')
    invoice.status = 'cancelled'
    invoice.save()
    invoice.usage.update(billed_in=None)
    if invoice.finance_invoice_id:
        invoice.finance_invoice.status = 'cancelled'
        invoice.finance_invoice.save()
    log(invoice.subscription, f'Facture {invoice.number} annulée : {reason}', user)
    return 'Facture annulée.'


@transaction.atomic
def renew(subscription, user=None):
    """Close the elapsed period and open the next one. Renewing twice is harmless."""
    subscription = Subscription.objects.select_for_update().select_related('plan__product', 'customer').get(pk=subscription.pk)
    if subscription.status == 'trial':
        activate(subscription, user)
        return 'Essai converti en abonnement.'
    usage_based = subscription.plan.billing_model == 'usage'
    if usage_based:
        issue_invoice(subscription, user)
    _set_period(subscription, subscription.period_end + timedelta(days=1))
    subscription.save()
    log(subscription, f'Renouvelé jusqu’au {subscription.period_end:%d/%m/%Y}', user)
    if not usage_based:
        issue_invoice(subscription, user)
    return 'Abonnement renouvelé.'


@transaction.atomic
def change_plan(subscription, user, plan, quantity, unit_price=None):
    """The new terms apply from the next invoice; past invoices keep theirs."""
    if plan.product_id != subscription.plan.product_id:
        raise ValidationError('Choisissez une formule du même produit.')
    before = f'{subscription.plan.name} × {subscription.quantity}'
    subscription.plan, subscription.quantity = plan, quantity
    subscription.unit_price = plan.price if unit_price is None else unit_price
    subscription.save()
    log(subscription, f'Formule : {before} → {plan.name} × {quantity}, dès la prochaine échéance', user)
    return 'Formule modifiée.'


@transaction.atomic
def cancel(subscription, user, reason, immediately=False):
    subscription.cancel_reason, subscription.cancelled_at = reason, timezone.now()
    subscription.auto_renew = False
    if immediately or subscription.status in ('draft', 'suspended'):
        subscription.status = 'cancelled'
        message = 'Abonnement résilié.'
    else:
        message = f"Résiliation programmée au {subscription.period_end:%d/%m/%Y}."
    subscription.save()
    log(subscription, f'{message} Motif : {reason}', user)
    return message


def suspend(subscription, user=None, reason='Impayé'):
    subscription.status = 'suspended'
    subscription.save()
    log(subscription, f'Suspendu : {reason}', user)
    return 'Abonnement suspendu.'


@transaction.atomic
def resume(subscription, user):
    if subscription.period_end and subscription.period_end < timezone.localdate():
        subscription.start_date = timezone.localdate()
        _set_period(subscription, subscription.start_date)
        if subscription.plan.billing_model != 'usage':
            subscription.save()
            issue_invoice(subscription, user)
    subscription.status = 'active'
    subscription.save()
    log(subscription, 'Abonnement repris', user)
    return 'Abonnement repris.'


def process_due(today=None):
    """Daily run: renewals, expiries, late invoices. Safe to run twice."""
    today = today or timezone.localdate()
    done = {'renewed': 0, 'expired': 0, 'past_due': 0, 'suspended': 0, 'errors': 0}
    ended = Subscription.objects.filter(status__in=Subscription.LIVE, period_end__lt=today).exclude(plan__billing_model='one_time')
    for subscription in ended.select_related('plan'):
        try:
            if subscription.auto_renew:
                for _ in range(24):       # catch up if the scheduler was down
                    renew(subscription)
                    subscription.refresh_from_db()
                    if subscription.period_end >= today:
                        break
                done['renewed'] += 1
            else:
                if subscription.plan.billing_model == 'usage':
                    issue_invoice(subscription)
                subscription.status = 'cancelled' if subscription.cancelled_at else 'expired'
                subscription.save()
                log(subscription, 'Fin de l’abonnement')
                done['expired'] += 1
        except Exception:
            logger.exception('Subscription %s could not be processed', subscription.pk)
            done['errors'] += 1
    late = SubscriptionInvoice.objects.filter(status__in=('open', 'partial'), due_date__lt=today)
    for subscription in Subscription.objects.filter(status='active', invoices__in=late).distinct():
        subscription.status = 'past_due'
        subscription.save()
        log(subscription, 'Facture échue impayée')
        done['past_due'] += 1
    very_late = late.filter(due_date__lt=today - timedelta(days=GRACE_DAYS))
    for subscription in Subscription.objects.filter(status='past_due', invoices__in=very_late).distinct():
        suspend(subscription, reason=f'Impayé depuis plus de {GRACE_DAYS} jours')
        done['suspended'] += 1
    return done
