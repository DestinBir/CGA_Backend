"""Keeps the ledger in step with the documents of the ``finance`` app.

Each document states the entries it should have. If the ledger disagrees, the
old entry is reversed and a new one posted, so history is never rewritten.
"""
import logging
from collections import namedtuple

from django.contrib.contenttypes.models import ContentType
from django.db import transaction
from django.utils import timezone

from apps.core.status import InvoiceStatus
from apps.finance.models import Expense, Invoice, Payment, Transaction

from . import services
from .chart import account
from .models import ZERO, JournalEntry
from .services import Line, money

logger = logging.getLogger(__name__)
Expected = namedtuple('Expected', 'date journal description currency lines')
MODELS = (Invoice, Payment, Expense, Transaction)
CASH_ONLY = {  # recognised when money moves
    'capital': '101', 'loan': '164', 'donation': '752', 'grant': '741', 'receivable_payment': '411',
    'debt_payment': '164', 'owners_draw': '108', 'loan_repayment': '164',
}


def expected(document):
    """{event: Expected} for the document's current state."""
    return {Invoice: _invoice, Payment: _payment, Expense: _expense, Transaction: _transaction}[type(document)](document)


def _invoice(invoice):
    if invoice.status in (InvoiceStatus.DRAFT, InvoiceStatus.CANCELLED):
        return {}
    net, tax = money(invoice.subtotal), money(invoice.tax_amount)
    if not net + tax:
        return {}
    project = invoice.project_id
    return {'issue': Expected(invoice.issue_date, 'sales', f'Facture {invoice.invoice_number} — {invoice.client}', 'USD', [
        Line(account(invoice.receivable_account_code), debit=net + tax, project_id=project),
        Line(account(invoice.revenue_account_code), credit=net, project_id=project),
        Line(account(invoice.tax_account_code), credit=tax, project_id=project)])}


def _original(document):
    """Amount and currency as the money actually moved."""
    if document.original_currency != 'USD' and document.original_amount:
        return money(document.original_amount), document.original_currency
    return money(document.amount), 'USD'


def _payment(payment):
    amount, currency = _original(payment)
    project = payment.invoice.project_id if payment.invoice_id else None
    return {'receipt': Expected(payment.payment_date, 'treasury', f'Encaissement {payment.client}', currency, [
        Line(account(payment.debit_account_code), debit=amount, project_id=project),
        Line(account(payment.credit_account_code), credit=amount, project_id=project)])}


def _expense(expense):
    amount, currency = _original(expense)
    return {'expense': Expected(expense.expense_date, 'treasury', f'Dépense : {expense.description}', currency, [
        Line(account(expense.ohada_account_code), debit=amount, project_id=expense.project_id),
        Line(account('571'), credit=amount, project_id=expense.project_id)])}


def _transaction(item):
    if item.status == 'cancelled':
        return {}
    income, total, paid = item.transaction_type == 'income', money(item.amount), money(item.paid_amount)
    code, bank, result = item.ohada_account_code or '', account('521'), {}
    if item.category in CASH_ONLY:
        third = account(code or CASH_ONLY[item.category], item.ohada_account_label)
    else:
        if item.category == 'receivable':        # counterpart unknown: an accountant classifies it
            third, counterpart = account('411'), account('471')
        elif item.category == 'debt':
            third, counterpart = account('164'), account('471')
        elif income:
            third, counterpart = account('411'), account(code if code.startswith('7') else '771')
        else:
            third, counterpart = account('401'), account(code if code[:1] in ('2', '6') else '658')
        lines = ([Line(third, debit=total), Line(counterpart, credit=total)] if income
                 else [Line(counterpart, debit=total), Line(third, credit=total)])
        result['accrual'] = Expected(item.transaction_date, 'sales' if income else 'purchases', item.description,
                                     'USD', lines)
    if paid:
        lines = ([Line(bank, debit=paid), Line(third, credit=paid)] if income
                 else [Line(third, debit=paid), Line(bank, credit=paid)])
        result['settlement'] = Expected(item.paid_date or item.transaction_date, 'treasury',
                                        f'Règlement : {item.description}', 'USD', lines)
    return result


def _signature(lines):
    return sorted((l.account.pk if hasattr(l, 'account') else l.account_id, money(l.debit), money(l.credit),
                   l.project_id or 0) for l in lines if money(l.debit) or money(l.credit))


def _entries(model, pk):
    return JournalEntry.objects.filter(source_type=ContentType.objects.get_for_model(model), source_id=pk)


def _prefix(model, pk, event):
    return f'{model._meta.model_name}:{pk}:{event}:'


def _matches(entry, want):
    late = entry.reference == 'régularisation'
    return ((late or entry.date == want.date) and entry.currency == want.currency
            and _signature(entry.lines.all()) == _signature(want.lines))


@transaction.atomic
def sync(model, pk, user=None):
    """Bring the ledger in line with one document. Returns the number of entries written."""
    document = model._default_manager.select_for_update().filter(pk=pk).first()
    wanted = expected(document) if document else {}
    active = {}
    for entry in _entries(model, pk).filter(status='posted', reversal_of=None).prefetch_related('lines__account'):
        active[entry.source_event.split(':')[2]] = entry
    written = 0
    for event in set(wanted) | set(active):
        want, entry = wanted.get(event), active.get(event)
        if entry and want and _matches(entry, want):
            continue
        if entry:
            services.reverse(entry, user, 'document modifié' if want else 'document annulé ou supprimé')
            written += 1
        if want:
            prefix = _prefix(model, pk, event)
            serial = JournalEntry.objects.filter(source_event__startswith=prefix).count() + 1
            closed = services.is_closed(want.date)
            services.post(want.lines, on=timezone.localdate() if closed else want.date, user=user,
                          description=want.description, journal=want.journal, currency=want.currency,
                          reference='régularisation' if closed else '', source=document, event=f'{prefix}{serial}')
            written += 1
    return written


def schedule(model, pk):
    """After commit, once the invoice and all of its lines are saved. ``robust``
    because a ledger problem must not undo the document: ``discrepancies`` lists it."""
    from apps.access.context import current_actor

    user = current_actor().user
    if user is not None and not user.pk:
        user = None

    def run():
        try:
            sync(model, pk, user)
        except Exception:
            logger.exception('Ledger posting failed for %s %s', model._meta.label, pk)
    transaction.on_commit(run)


def discrepancies():
    """Documents whose ledger entries differ from their current state."""
    found = []
    for model in MODELS:
        kind = ContentType.objects.get_for_model(model)
        entries = {}
        for entry in JournalEntry.objects.filter(source_type=kind, status='posted', reversal_of=None
                                                 ).prefetch_related('lines__account'):
            entries.setdefault(entry.source_id, {})[entry.source_event.split(':')[2]] = entry
        queryset = model._default_manager.all()
        if model is Invoice:
            queryset = queryset.select_related('client').prefetch_related('line_items')
        elif model is Payment:
            queryset = queryset.select_related('client', 'invoice')
        for document in queryset:
            wanted, actual = expected(document), entries.pop(document.pk, {})
            if set(wanted) != set(actual) or not all(_matches(actual[e], wanted[e]) for e in wanted):
                found.append((document, 'Non comptabilisé' if not actual else 'Écart avec le grand livre'))
        for pk, actual in entries.items():
            found.append((next(iter(actual.values())), 'Document supprimé, écriture encore active'))
    return found


def sync_all(user=None):
    """Used by the back-fill command and by the nightly check. Safe to repeat."""
    written, errors = 0, []
    for model in MODELS:
        pks = set(model._default_manager.values_list('pk', flat=True))
        kind = ContentType.objects.get_for_model(model)
        pks |= set(JournalEntry.objects.filter(source_type=kind).values_list('source_id', flat=True))
        for pk in sorted(pks):
            try:
                written += sync(model, pk, user)
            except Exception as error:
                errors.append((model._meta.label, pk, str(error)))
    return written, errors
