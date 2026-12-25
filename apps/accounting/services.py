"""Every ledger write goes through this module."""
from collections import defaultdict, namedtuple
from decimal import ROUND_HALF_UP, Decimal

from django.contrib.contenttypes.models import ContentType
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from apps.access import audit

from .chart import account
from .models import (
    ZERO, Budget, ExchangeRate, FinancialApproval, JournalEntry, JournalLine, PayrollRun, Payslip, Period, Sequence,
    SupplierBill, SupplierPayment,
)

BASE_CURRENCY = 'USD'
CENT = Decimal('0.01')
PREFIX = {'general': 'OD', 'sales': 'VE', 'purchases': 'AC', 'treasury': 'TR', 'payroll': 'PA'}
Line = namedtuple('Line', 'account debit credit label project_id department_id', defaults=(ZERO, ZERO, '', None, None))


def money(value):
    return Decimal(value or 0).quantize(CENT, ROUND_HALF_UP)


# ------------------------------------------------------------------ currency

def rate_for(currency, on):
    """Units of ``currency`` for 1 USD on a date. No rate, no posting: never guess."""
    if currency == BASE_CURRENCY:
        return Decimal(1)
    rate = ExchangeRate.objects.filter(currency=currency, valid_from__lte=on).order_by('-valid_from').first()
    if rate is None:
        raise ValidationError(f'Aucun taux de change {currency} applicable au {on:%d/%m/%Y}.')
    return rate.rate


def to_base(amount, currency, on):
    return money(Decimal(amount) / rate_for(currency, on))


# ------------------------------------------------------------------ periods

def period_of(on):
    return Period.objects.filter(start_date__lte=on, end_date__gte=on).first()


def is_closed(on):
    period = period_of(on)
    return period is not None and period.status == 'closed'


@transaction.atomic
def close_period(period, user):
    pending = JournalEntry.objects.filter(status__in=('draft', 'pending'), date__range=(period.start_date, period.end_date))
    if pending.exists():
        raise ValidationError(f'{pending.count()} écriture(s) de cette période ne sont pas validées.')
    period.status, period.closed_by, period.closed_at = 'closed', user, timezone.now()
    period.save()
    return 'Période clôturée.'


def reopen_period(period, user, reason):
    period.status, period.closed_by, period.closed_at = 'open', None, None
    period.save()
    return 'Période rouverte.'


# ------------------------------------------------------------------ entries

def next_number(journal, on):
    key = f'{PREFIX[journal]}-{on.year}'
    Sequence.objects.get_or_create(key=key)
    sequence = Sequence.objects.select_for_update().get(key=key)
    sequence.value += 1
    sequence.save(update_fields=['value'])
    return f'{key}-{sequence.value:05d}'


def _finalize(entry, user):
    """Check, value in base currency, number and seal an entry."""
    lines = list(entry.lines.select_related('account'))
    if len(lines) < 2:
        raise ValidationError('Une écriture comporte au moins deux lignes.')
    if any(not line.account.is_active for line in lines):
        raise ValidationError('Un compte de cette écriture est désactivé.')
    debit, credit = sum(l.debit for l in lines), sum(l.credit for l in lines)
    if debit != credit:
        raise ValidationError(f'Écriture déséquilibrée : débit {debit}, crédit {credit}.')
    if is_closed(entry.date):
        raise ValidationError('La période comptable est clôturée.')
    entry.exchange_rate = rate_for(entry.currency, entry.date)
    for line in lines:
        line.base_debit = money(line.debit / entry.exchange_rate)
        line.base_credit = money(line.credit / entry.exchange_rate)
    # Converting line by line can leave a few cents: carry them on the largest line of the lighter side.
    gap = sum(l.base_debit for l in lines) - sum(l.base_credit for l in lines)
    if gap > 0:
        max(lines, key=lambda l: l.base_credit).base_credit += gap
    elif gap < 0:
        max(lines, key=lambda l: l.base_debit).base_debit -= gap
    for line in lines:
        line.save(_service=True)
    entry.number = next_number(entry.journal, entry.date)
    entry.status, entry.posted_by, entry.posted_at = 'posted', user, timezone.now()
    entry.save(_service=True)
    return entry


@transaction.atomic
def post(lines, *, on, description, user, journal='general', currency=BASE_CURRENCY, reference='', source=None,
         event=None, reversal_of=None):
    entry = JournalEntry(journal=journal, date=on, description=description[:255], currency=currency,
                         reference=reference[:100], created_by=user, reversal_of=reversal_of, source_event=event)
    if source is not None:
        entry.source_type = ContentType.objects.get_for_model(source)
        entry.source_id = source.pk
    entry.save()
    JournalLine.objects.bulk_create([
        JournalLine(entry=entry, account=l.account, debit=money(l.debit), credit=money(l.credit), label=l.label[:255],
                    project_id=l.project_id, department_id=l.department_id)
        for l in lines if money(l.debit) or money(l.credit)])
    return _finalize(entry, user)


@transaction.atomic
def reverse(entry, user, reason, on=None):
    entry = JournalEntry.objects.select_for_update().get(pk=entry.pk)
    if entry.status != 'posted':
        raise ValidationError('Seule une écriture validée peut être extournée.')
    if entry.reversal_of_id:
        raise ValidationError("Une extourne ne s'extourne pas : passez une nouvelle écriture.")
    on = on or timezone.localdate()
    if is_closed(on):
        raise ValidationError("La période de l'extourne est clôturée.")
    mirror = JournalEntry(journal=entry.journal, date=on, currency=entry.currency, reference=entry.reference,
                          exchange_rate=entry.exchange_rate, created_by=user, reversal_of=entry,
                          description=f'Extourne {entry.number} : {reason}'[:255], source_type=entry.source_type,
                          source_id=entry.source_id)
    mirror.save()
    # Same rate and same base amounts as the original, so the two cancel exactly.
    JournalLine.objects.bulk_create([
        JournalLine(entry=mirror, account=l.account, label=l.label, debit=l.credit, credit=l.debit,
                    base_debit=l.base_credit, base_credit=l.base_debit, project_id=l.project_id,
                    department_id=l.department_id) for l in entry.lines.all()])
    mirror.number = next_number(mirror.journal, on)
    mirror.status, mirror.posted_by, mirror.posted_at = 'posted', user, timezone.now()
    mirror.save(_service=True)
    entry.status = 'reversed'
    entry.save(_service=True)
    audit.record('reverse', entry, user=user, module='accounting', changes={'reason': reason, 'by': mirror.number})
    return mirror


def reverse_action(entry, user, reason, on):
    if entry.source_event:
        raise ValidationError('Cette écriture provient d’un document : corrigez ou annulez le document.')
    return f'Extourne {reverse(entry, user, reason, on).number} enregistrée.'


# ------------------------------------------------------------------ approvals

def _separate(obj, user):
    """Whoever prepares does not approve. A superuser may, and the trail shows it."""
    if obj.created_by_id == user.pk and not user.is_superuser:
        raise PermissionDenied('Vous avez préparé ce document : une autre personne doit l’approuver.')


def decide(obj, user, decision, *, amount=None, currency='', note=''):
    return FinancialApproval.objects.create(
        content_type=ContentType.objects.get_for_model(obj), object_id=obj.pk, target_label=str(obj)[:255],
        decision=decision, amount=amount, currency=currency, note=note, decided_by=user)


def submit(obj, user):
    if isinstance(obj, JournalEntry):
        totals = [(l.debit, l.credit) for l in obj.lines.all()]
        if len(totals) < 2 or sum(t[0] for t in totals) != sum(t[1] for t in totals):
            raise ValidationError('Équilibrez l’écriture avant de la soumettre.')
    if isinstance(obj, Budget) and not obj.lines.exists():
        raise ValidationError('Ajoutez au moins une ligne budgétaire.')
    if isinstance(obj, PayrollRun) and not obj.payslips.exists():
        raise ValidationError('Générez les bulletins avant de soumettre.')
    obj.status = 'pending'
    obj.save()
    _notify_approvers(obj)
    return 'Soumis pour approbation.'


def _notify_approvers(obj):
    from apps.erp.resource import by_model
    from apps.notifications.models import Category
    from apps.notifications.services import notify, users_allowed

    resource = by_model[type(obj)]
    notify(users_allowed(resource.code('approve')), 'Approbation financière demandée',
           f'{resource.label} : {obj}', category=Category.APPROVAL, link=resource.url('detail', obj.pk))


@transaction.atomic
def approve_entry(entry, user, note=''):
    _separate(entry, user)
    amount = entry.total
    _finalize(entry, user)
    decide(entry, user, 'approved', amount=amount, currency=entry.currency, note=note)
    return f'Écriture {entry.number} validée.'


def send_back(obj, user, note):
    obj.status = 'draft'
    obj.save()
    decide(obj, user, 'rejected', note=note)
    return 'Renvoyé en brouillon.'


@transaction.atomic
def approve_budget(budget, user, note=''):
    _separate(budget, user)
    budget.status, budget.approved_by = 'approved', user
    budget.save()
    decide(budget, user, 'approved', amount=budget.planned, currency=BASE_CURRENCY, note=note)
    return 'Budget approuvé.'


def close_budget(budget, user):
    budget.status = 'closed'
    budget.save()
    return 'Budget clos.'


# ------------------------------------------------------------------ suppliers

@transaction.atomic
def approve_bill(bill, user, note=''):
    _separate(bill, user)
    bill.status, bill.approved_by = 'approved', user
    bill.save()
    post([Line(bill.expense_account, debit=bill.amount, project_id=bill.project_id, department_id=bill.department_id),
          Line(account('401'), credit=bill.amount, label=str(bill.supplier))],
         on=bill.bill_date, description=f'Facture {bill}', user=user, journal='purchases', currency=bill.currency,
         reference=bill.bill_number, source=bill, event=f'bill:{bill.pk}')
    decide(bill, user, 'approved', amount=bill.amount, currency=bill.currency, note=note)
    return 'Facture approuvée et comptabilisée.'


def reject_bill(bill, user, note):
    bill.status = 'rejected'
    bill.save()
    decide(bill, user, 'rejected', amount=bill.amount, currency=bill.currency, note=note)
    return 'Facture rejetée.'


@transaction.atomic
def pay_bill(bill, user, treasury, amount, date, reference=''):
    bill = SupplierBill.objects.select_for_update().get(pk=bill.pk)
    amount = money(amount)
    if bill.status not in ('approved', 'partial'):
        raise ValidationError('Cette facture n’est pas à payer.')
    if treasury.currency != bill.currency:
        raise ValidationError(f'Choisissez une caisse ou une banque en {bill.currency}.')
    if not 0 < amount <= bill.outstanding:
        raise ValidationError(f'Le reste à payer est de {bill.outstanding} {bill.currency}.')
    if date < bill.bill_date:
        raise ValidationError('Le paiement ne peut pas précéder la facture.')
    payment = SupplierPayment.objects.create(bill=bill, treasury=treasury, amount=amount, date=date,
                                             reference=reference, created_by=user)
    post([Line(account('401'), debit=amount, label=str(bill.supplier)), Line(treasury.account, credit=amount)],
         on=date, description=f'Paiement {bill}', user=user, journal='treasury', currency=bill.currency,
         reference=reference, source=payment, event=f'bill-payment:{payment.pk}')
    _exchange_difference(payment, user)
    bill.status = 'paid' if bill.outstanding <= 0 else 'partial'
    bill.save()
    return f'Paiement enregistré, reste {bill.outstanding} {bill.currency}.'


def _exchange_difference(payment, user):
    """The debt was valued at the bill's rate, the cash at today's."""
    bill = payment.bill
    if bill.currency == BASE_CURRENCY:
        return
    gap = to_base(payment.amount, bill.currency, payment.date) - to_base(payment.amount, bill.currency, bill.bill_date)
    if not gap:
        return
    supplier, size = account('401'), abs(gap)
    lines = ([Line(account('676'), debit=size), Line(supplier, credit=size)] if gap > 0
             else [Line(supplier, debit=size), Line(account('776'), credit=size)])
    post(lines, on=payment.date, description=f'Écart de change {bill}', user=user, source=payment,
         event=f'bill-payment-fx:{payment.pk}')


# ------------------------------------------------------------------ payroll

@transaction.atomic
def generate_payslips(payroll, user):
    """Contractual amounts only. Social and tax deductions are entered by the
    payroll officer: their rates are statutory and are not guessed here."""
    import calendar

    from apps.hr.models import Employee, SalaryRecord

    end = payroll.month.replace(day=calendar.monthrange(payroll.month.year, payroll.month.month)[1])
    present = set(payroll.payslips.values_list('employee_id', flat=True))
    employees = Employee.objects.filter(hired_on__lte=end).filter(Q(left_on__isnull=True) | Q(left_on__gte=payroll.month))
    created = missing = 0
    for employee in employees.exclude(pk__in=present):
        salary = SalaryRecord.current(employee, end)
        if salary is None:
            missing += 1
        elif salary.currency == payroll.currency:
            Payslip.objects.create(payroll=payroll, employee=employee, base_salary=salary.amount)
            created += 1
    return f'{created} bulletin(s) créé(s)' + (f', {missing} employé(s) sans salaire enregistré.' if missing else '.')


@transaction.atomic
def approve_payroll(payroll, user, note=''):
    _separate(payroll, user)
    slips = list(payroll.payslips.select_related('employee'))
    if any(slip.net < 0 for slip in slips):
        raise ValidationError('Un bulletin a un net négatif.')
    gross = defaultdict(Decimal)
    for slip in slips:
        gross[slip.employee.department_id] += slip.gross
    wages = account('661')
    lines = [Line(wages, debit=total, department_id=department) for department, total in gross.items()]
    lines += [Line(account('422'), credit=sum(s.net for s in slips), label='Net à payer'),
              Line(account('431'), credit=sum(s.social for s in slips), label='Cotisations'),
              Line(account('447'), credit=sum(s.tax for s in slips), label='Impôt retenu'),
              Line(account('427'), credit=sum(s.other_deductions for s in slips), label='Autres retenues')]
    payroll.status, payroll.approved_by = 'approved', user
    payroll.save()
    post(lines, on=_month_end(payroll.month), description=str(payroll), user=user, journal='payroll',
         currency=payroll.currency, source=payroll, event=f'payroll:{payroll.pk}')
    decide(payroll, user, 'approved', amount=payroll.gross, currency=payroll.currency, note=note)
    return 'Paie approuvée et comptabilisée.'


def _month_end(month):
    import calendar
    return month.replace(day=calendar.monthrange(month.year, month.month)[1])


@transaction.atomic
def pay_payroll(payroll, user, treasury, date):
    if treasury.currency != payroll.currency:
        raise ValidationError(f'Choisissez une caisse ou une banque en {payroll.currency}.')
    net = payroll.net
    post([Line(account('422'), debit=net), Line(treasury.account, credit=net)], on=date,
         description=f'Règlement {payroll}', user=user, journal='treasury', currency=payroll.currency,
         source=payroll, event=f'payroll-payment:{payroll.pk}')
    accrued, paid = to_base(net, payroll.currency, _month_end(payroll.month)), to_base(net, payroll.currency, date)
    if accrued != paid:
        size = abs(paid - accrued)
        lines = ([Line(account('676'), debit=size), Line(account('422'), credit=size)] if paid > accrued
                 else [Line(account('422'), debit=size), Line(account('776'), credit=size)])
        post(lines, on=date, description=f'Écart de change {payroll}', user=user, source=payroll,
             event=f'payroll-fx:{payroll.pk}')
    payroll.status, payroll.paid_from, payroll.paid_on = 'paid', treasury, date
    payroll.save()
    return 'Paie réglée.'
