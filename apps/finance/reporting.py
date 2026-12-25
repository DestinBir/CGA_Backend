from collections import defaultdict
from datetime import date
from decimal import Decimal

from django.db.models import Sum
from django.db.models.functions import TruncMonth

from apps.core.status import InvoiceStatus
from apps.finance.models import Expense, Invoice, Transaction
from apps.finance.services import EXPENSE_TRANSACTION_CATEGORIES, REVENUE_TRANSACTION_CATEGORIES


def build_management_report(start_date, end_date):
    """Summarize recorded operating activity, not a statutory balance sheet."""
    invoices = Invoice.objects.filter(issue_date__range=(start_date, end_date)).exclude(
        status__in=(InvoiceStatus.DRAFT, InvoiceStatus.CANCELLED)
    ).prefetch_related('line_items')
    expenses = Expense.objects.filter(expense_date__range=(start_date, end_date))
    external = Transaction.objects.filter(transaction_date__range=(start_date, end_date)).exclude(status='cancelled')
    external_income = external.filter(transaction_type='income', category__in=REVENUE_TRANSACTION_CATEGORIES)
    external_expenses = external.filter(transaction_type='expense', category__in=EXPENSE_TRANSACTION_CATEGORIES)

    revenue_by_month = defaultdict(Decimal)
    expense_by_month = defaultdict(Decimal)
    for invoice in invoices:
        revenue_by_month[invoice.issue_date.replace(day=1)] += invoice.subtotal
    for queryset, date_field, target in (
        (expenses, 'expense_date', expense_by_month),
        (external_income, 'transaction_date', revenue_by_month),
        (external_expenses, 'transaction_date', expense_by_month),
    ):
        for row in queryset.order_by().annotate(month=TruncMonth(date_field)).values('month').annotate(total=Sum('amount')):
            target[row['month']] += row['total']

    first_month = date(start_date.year, start_date.month, 1)
    last_month = date(end_date.year, end_date.month, 1)
    months = []
    current = first_month
    while current <= last_month:
        revenue = revenue_by_month[current]
        spending = expense_by_month[current]
        months.append({
            'label': current.strftime('%m/%Y'),
            'revenue': revenue,
            'expense': spending,
            'result': revenue - spending,
        })
        if current == last_month:
            break
        current = date(current.year + (current.month == 12), current.month % 12 + 1, 1)

    categories = []
    for queryset, choices, suffix in (
        (expenses, Expense.EXPENSE_CATEGORY, 'dépense'),
        (external_expenses, Transaction.CATEGORY_CHOICES, 'transaction'),
    ):
        labels = dict(choices)
        rows = queryset.order_by().values('category').annotate(total=Sum('amount'))
        categories.extend({
            'label': f"{labels.get(row['category'], row['category'])} ({suffix})",
            'total': row['total'],
        } for row in rows)
    categories.sort(key=lambda item: (-item['total'], item['label']))

    revenue = sum((month['revenue'] for month in months), Decimal('0'))
    spending = sum((month['expense'] for month in months), Decimal('0'))
    return {
        'revenue': revenue,
        'expenses': spending,
        'result': revenue - spending,
        'months': months,
        'categories': categories,
        'chart_data': {
            'labels': [month['label'] for month in months],
            'revenue': [float(month['revenue']) for month in months],
            'expenses': [float(month['expense']) for month in months],
            'result': [float(month['result']) for month in months],
            'category_labels': [row['label'] for row in categories],
            'category_totals': [float(row['total']) for row in categories],
        },
    }
