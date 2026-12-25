"""Financial statements, computed from posted ledger lines only, in USD."""
from collections import OrderedDict
from datetime import timedelta
from decimal import Decimal

from django.db.models import Sum
from django.db.models.functions import TruncMonth

from .models import ZERO, Account, JournalEntry, JournalLine

CASH = '5'


def lines(start=None, end=None, **filters):
    queryset = JournalLine.objects.filter(entry__status__in=JournalEntry.LEDGER, **filters)
    if start:
        queryset = queryset.filter(entry__date__gte=start)
    if end:
        queryset = queryset.filter(entry__date__lte=end)
    return queryset


def _by_account(queryset):
    return {row['account']: (row['d'] or ZERO, row['c'] or ZERO) for row in queryset.order_by().values('account')
            .annotate(d=Sum('base_debit'), c=Sum('base_credit'))}


def trial_balance(start, end):
    opening, movement = _by_account(lines(end=start - timedelta(days=1))), _by_account(lines(start, end))
    rows = []
    for account in Account.objects.filter(pk__in=set(opening) | set(movement)):
        before = opening.get(account.pk, (ZERO, ZERO))
        debit, credit = movement.get(account.pk, (ZERO, ZERO))
        closing = before[0] - before[1] + debit - credit
        rows.append({'account': account, 'opening': before[0] - before[1], 'debit': debit, 'credit': credit,
                     'closing': closing, 'closing_debit': max(closing, ZERO), 'closing_credit': max(-closing, ZERO)})
    totals = {key: sum((row[key] for row in rows), ZERO) for key in ('debit', 'credit', 'closing_debit', 'closing_credit')}
    totals['balanced'] = totals['debit'] == totals['credit'] and totals['closing_debit'] == totals['closing_credit']
    return rows, totals


def _natural(kinds, start=None, end=None, **filters):
    rows = []
    amounts = _by_account(lines(start, end, account__account_type__in=kinds, **filters))
    for account in Account.objects.filter(pk__in=amounts):
        debit, credit = amounts[account.pk]
        amount = debit - credit if account.is_debit_normal else credit - debit
        if amount:
            rows.append((account, amount))
    return rows, sum((amount for _, amount in rows), ZERO)


def profit_and_loss(start, end, **filters):
    income, total_income = _natural(['income'], start, end, **filters)
    expenses, total_expenses = _natural(['expense'], start, end, **filters)
    return {'income': income, 'total_income': total_income, 'expenses': expenses, 'total_expenses': total_expenses,
            'result': total_income - total_expenses}


def balance_sheet(on):
    assets, total_assets = _natural(['asset'], end=on)
    liabilities, total_liabilities = _natural(['liability'], end=on)
    equity, total_equity = _natural(['equity'], end=on)
    result = profit_and_loss(None, on)['result']
    return {'assets': assets, 'total_assets': total_assets, 'liabilities': liabilities,
            'total_liabilities': total_liabilities, 'equity': equity, 'total_equity': total_equity, 'result': result,
            'total_funding': total_liabilities + total_equity + result,
            'balanced': total_assets == total_liabilities + total_equity + result}


def monthly_result(start, end):
    rows = lines(start, end, account__account_type__in=['income', 'expense']).order_by().annotate(
        month=TruncMonth('entry__date')).values('month', 'account__account_type').annotate(
        d=Sum('base_debit'), c=Sum('base_credit'))
    months = OrderedDict()
    current = start.replace(day=1)
    while current <= end:
        months[current] = {'income': ZERO, 'expense': ZERO}
        current = (current + timedelta(days=32)).replace(day=1)
    for row in rows:
        net = (row['d'] or ZERO) - (row['c'] or ZERO)
        kind = row['account__account_type']
        months[row['month']][kind] += net if kind == 'expense' else -net
    return months


def cash_flow(start, end):
    """Direct method: each cash movement is classed by what it was exchanged for."""
    opening = sum((d - c for d, c in _by_account(
        lines(end=start - timedelta(days=1), account__code__startswith=CASH)).values()), ZERO)
    sections = OrderedDict((key, {'label': label, 'inflow': ZERO, 'outflow': ZERO, 'net': ZERO}) for key, label in (
        ('operating', 'Activités opérationnelles'), ('investing', "Activités d'investissement"),
        ('financing', 'Activités de financement')))
    moved = JournalEntry.objects.filter(status__in=JournalEntry.LEDGER, date__range=(start, end),
                                        lines__account__code__startswith=CASH).distinct().prefetch_related('lines__account')
    for entry in moved:
        cash, others = ZERO, []
        for line in entry.lines.all():
            if line.account.code.startswith(CASH):
                cash += line.base_debit - line.base_credit
            else:
                others.append((line.base_debit + line.base_credit, line.account.code))
        if not cash or not others:      # transfer between two cash accounts
            continue
        code = max(others)[1]
        key = 'investing' if code[0] == '2' else 'financing' if code[0] == '1' else 'operating'
        sections[key]['inflow' if cash > 0 else 'outflow'] += abs(cash)
        sections[key]['net'] += cash
    net = sum((s['net'] for s in sections.values()), ZERO)
    closing = sum((d - c for d, c in _by_account(lines(end=end, account__code__startswith=CASH)).values()), ZERO)
    return {'opening': opening, 'sections': list(sections.values()), 'net': net, 'closing': closing,
            'reconciled': opening + net == closing}


def general_ledger(account, start, end):
    sign = 1 if account.is_debit_normal else -1
    before = _by_account(lines(end=start - timedelta(days=1), account=account)).get(account.pk, (ZERO, ZERO))
    balance = opening = (before[0] - before[1]) * sign
    rows = []
    for line in lines(start, end, account=account).select_related('entry').order_by('entry__date', 'entry_id', 'pk'):
        balance += (line.base_debit - line.base_credit) * sign
        rows.append({'line': line, 'entry': line.entry, 'balance': balance})
    return {'opening': opening, 'rows': rows, 'closing': balance}


def aging(items, today):
    """[(party, document, due_date, amount)] -> buckets per party."""
    buckets = OrderedDict((k, Decimal(0)) for k in ('À échoir', '1–30 j', '31–60 j', '61–90 j', '> 90 j'))
    parties = {}
    for party, document, due, amount in items:
        late = (today - due).days
        key = ('À échoir' if late <= 0 else '1–30 j' if late <= 30 else '31–60 j' if late <= 60
               else '61–90 j' if late <= 90 else '> 90 j')
        row = parties.setdefault(party, OrderedDict((k, ZERO) for k in buckets))
        row[key] += amount
        buckets[key] += amount
    return {'headers': list(buckets), 'rows': [(p, list(r.values()), sum(r.values())) for p, r in parties.items()],
            'totals': list(buckets.values()), 'total': sum(buckets.values(), ZERO)}


def receivables(today):
    from apps.core.status import InvoiceStatus
    from apps.finance.models import Invoice
    invoices = Invoice.objects.exclude(status__in=(InvoiceStatus.DRAFT, InvoiceStatus.CANCELLED, InvoiceStatus.PAID)
                                       ).select_related('client').prefetch_related('line_items', 'payments')
    return aging([(str(i.client), i, i.due_date, i.outstanding_amount) for i in invoices if i.outstanding_amount], today)


def payables(today):
    from .models import SupplierBill
    from .services import to_base
    bills = SupplierBill.objects.filter(status__in=('approved', 'partial')).select_related('supplier').prefetch_related('payments')
    return aging([(str(b.supplier), b, b.due_date, to_base(b.outstanding, b.currency, b.bill_date)) for b in bills], today)
