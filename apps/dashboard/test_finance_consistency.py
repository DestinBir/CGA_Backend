from datetime import timedelta
from decimal import Decimal
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from apps.clients.models import Client
from apps.core.status import InvoiceStatus
from apps.finance.models import Expense, ExternalTransaction, Invoice, InvoiceLineItem, Payment
from apps.finance.services import InvoiceService
from apps.finance.reporting import build_management_report


@patch('apps.dashboard.middleware.AutoMarkOverdueMiddleware._check_overdue_invoices')
class FinanceConsistencyTests(TestCase):
    def setUp(self):
        user = get_user_model().objects.create_user(username='finance-user', password='password', role='finance')
        self.client.force_login(user)
        self.customer = Client.objects.create(
            name='Customer', email='customer@example.com', phone='123', contact_person='Contact'
        )
        today = timezone.localdate()
        previous_month = today.replace(day=1) - timedelta(days=1)
        self.invoice = Invoice.objects.create(
            client=self.customer, amount=None, tax_rate=Decimal('10'),
            issue_date=previous_month, due_date=previous_month,
            status=InvoiceStatus.SENT,
        )
        InvoiceLineItem.objects.create(invoice=self.invoice, libelle='Service', quantity=1, unit_price=100)
        Payment.objects.create(client=self.customer, invoice=self.invoice, amount=40, payment_method='cash')
        Payment.objects.create(client=self.customer, amount=15, payment_method='cash')
        Invoice.objects.create(
            client=self.customer, amount=1000, issue_date=today,
            due_date=today, status=InvoiceStatus.DRAFT,
        )
        Expense.objects.create(category='rent', description='Rent', amount=10, expense_date=today)
        ExternalTransaction.objects.create(
            description='Income', amount=20, transaction_type='income', category='other_income',
            ohada_account_code='771', transaction_date=today,
        )
        ExternalTransaction.objects.create(
            description='Subscription', amount=7, transaction_type='expense', category='subscription',
            ohada_account_code='628', transaction_date=today,
        )

    def test_report_supports_last_representable_month(self, _overdue):
        from datetime import date
        report = build_management_report(date(9999, 12, 1), date(9999, 12, 31))
        self.assertEqual(report['months'][0]['label'], '12/9999')

    def test_outstanding_balances_match_across_finance_and_client(self, _overdue):
        self.invoice.refresh_from_db()
        self.assertEqual(self.invoice.status, InvoiceStatus.PARTIALLY_PAID)
        self.assertEqual(self.customer.outstanding_balance, Decimal('70'))
        statistics = InvoiceService.get_client_invoice_statistics(self.customer)
        self.assertEqual(statistics['pending_invoices'], 1)
        self.assertEqual(statistics['pending_amount'], Decimal('70'))
        self.assertEqual(statistics['overdue_amount'], Decimal('70'))
        response = self.client.get(reverse('dashboard:finance_overview'))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context['pending_amount'], Decimal('70'))
        self.assertEqual(response.context['overdue_amount'], Decimal('70'))
        self.assertEqual(response.context['invoice_stats']['sent']['count'], 1)
        response = self.client.get(reverse('dashboard:invoice_list'))
        self.assertEqual(response.context['revenue']['pending'], Decimal('70'))

    def test_monthly_trend_uses_same_income_and_expense_rules(self, _overdue):
        response = self.client.get(reverse('dashboard:finance_overview'))
        month = response.context['monthly_data'][-1]
        self.assertEqual(month['revenue'], Decimal('20'))
        self.assertEqual(month['expense'], Decimal('17'))
        self.assertEqual(response.context['total_revenue'], Decimal('120'))
        self.assertEqual(response.context['total_expenses'], Decimal('17'))
        self.assertEqual(sum(row['total'] for row in response.context['expense_by_category']), Decimal('17'))

    def test_legacy_finance_dashboard_uses_same_outstanding_balances(self, _overdue):
        response = self.client.get(reverse('finance:dashboard'))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context['pending_amount'], Decimal('70'))
        self.assertEqual(response.context['overdue_amount'], Decimal('70'))
        self.assertEqual(response.context['monthly_data'][-1]['revenue'], Decimal('20'))

    def test_invoice_list_totals_and_overdue_agree_between_interfaces(self, _overdue):
        dashboard = self.client.get(reverse('dashboard:invoice_list'))
        legacy = self.client.get(reverse('finance:invoice_list'))
        self.assertEqual(dashboard.context['stats']['pending'], 1)
        self.assertEqual(dashboard.context['stats']['overdue'], 1)
        self.assertEqual(legacy.context['stats']['pending'], 1)
        self.assertEqual(legacy.context['stats']['overdue'], 1)
        self.assertEqual(legacy.context['revenue']['pending'], Decimal('70'))
        self.assertEqual(dashboard.context['revenue']['pending'], legacy.context['revenue']['pending'])
        self.assertEqual(list(InvoiceService.get_overdue_invoices()), [self.invoice])

    def test_invoice_payment_form_preserves_all_entered_fields(self, _overdue):
        payment_date = timezone.localdate() - timedelta(days=2)
        response = self.client.post(reverse('dashboard:payment_create'), {
            'client': self.customer.pk,
            'invoice': self.invoice.pk,
            'amount': '20.00',
            'payment_method': 'cash',
            'payment_date': payment_date.isoformat(),
            'debit_account_code': '571',
            'credit_account_code': '412',
            'reference': 'CASH-2026',
            'notes': 'Historical payment',
        })
        self.assertRedirects(response, reverse('dashboard:payment_list'))
        payment = Payment.objects.get(reference='CASH-2026')
        self.assertEqual(payment.payment_date, payment_date)
        self.assertEqual(payment.debit_account_code, '571')
        self.assertEqual(payment.credit_account_code, '412')
        self.assertEqual(payment.notes, 'Historical payment')
        self.assertEqual(payment.recorded_by.username, 'finance-user')
        self.invoice.refresh_from_db()
        self.assertEqual(self.invoice.outstanding_amount, Decimal('50'))

    def test_unspecified_payment_amount_settles_only_outstanding_balance(self, _overdue):
        payment = InvoiceService.mark_invoice_as_paid(self.invoice, payment_method='cash')
        self.assertEqual(payment.amount, Decimal('70'))
        self.invoice.refresh_from_db()
        self.assertEqual(self.invoice.status, InvoiceStatus.PAID)
        self.assertEqual(self.invoice.outstanding_amount, Decimal('0'))

    def test_invoice_payment_form_rejects_overpayment(self, _overdue):
        response = self.client.post(reverse('dashboard:payment_create'), {
            'client': self.customer.pk, 'invoice': self.invoice.pk,
            'amount': '71.00', 'payment_method': 'cash',
            'payment_date': timezone.localdate().isoformat(),
            'credit_account_code': '411',
        })
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'dépasse le reste dû')
        self.assertEqual(self.invoice.payments.count(), 1)

    def test_legacy_payment_endpoint_defaults_to_outstanding_balance(self, _overdue):
        response = self.client.post(reverse('finance:record_payment', args=[self.invoice.pk]), {'method': 'cash'})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(Payment.objects.get(pk=response.json()['payment_id']).amount, Decimal('70'))

    def test_incomplete_statutory_report_is_not_presented_as_a_pdf(self, _overdue):
        response = self.client.get(reverse('dashboard:balance_sheet'))
        self.assertContains(response, 'pas un bilan comptable statutaire')
        response = self.client.get(reverse('dashboard:balance_sheet_pdf'))
        self.assertEqual(response.status_code, 503)
        self.assertTrue(response['Content-Type'].startswith('text/plain'))

    def test_management_report_matches_finance_totals_and_category_breakdown(self, _overdue):
        today = timezone.localdate()
        start = today.replace(day=1) - timedelta(days=1)
        end = today
        response = self.client.get(reverse('dashboard:balance_sheet'), {
            'start_date': start.isoformat(), 'end_date': end.isoformat(),
        })
        self.assertEqual(response.status_code, 200)
        report = response.context['report']
        self.assertEqual(report['revenue'], Decimal('120'))
        self.assertEqual(report['expenses'], Decimal('17'))
        self.assertEqual(report['result'], Decimal('103'))
        self.assertEqual(sum(row['total'] for row in report['categories']), Decimal('17'))
        self.assertEqual(report['chart_data']['revenue'], [100.0, 20.0])
        self.assertEqual(report['chart_data']['expenses'], [0.0, 17.0])
        self.assertContains(response, 'report-monthly-chart')
        self.assertContains(response, 'report-category-chart')
        self.assertEqual(
            InvoiceService.financial_totals(start, end)['net_profit'], report['result']
        )

    def test_management_report_defaults_to_current_calendar_year_and_validates_dates(self, _overdue):
        today = timezone.localdate()
        response = self.client.get(reverse('dashboard:balance_sheet'))
        self.assertEqual(len(response.context['report']['months']), 12)
        self.assertEqual(response.context['report']['months'][0]['label'], f'01/{today.year}')
        self.assertEqual(response.context['report']['months'][-1]['label'], f'12/{today.year}')
        self.assertContains(response, f'value="{today.year}-01-01"')
        self.assertContains(response, f'value="{today.year}-12-31"')
        for start, end in [('invalid', today.isoformat()), ('2024-02-01', '2024-01-01'), ('2000-01-01', '2020-01-01')]:
            response = self.client.get(reverse('dashboard:balance_sheet'), {'start_date': start, 'end_date': end})
            self.assertEqual(response.status_code, 400)
            self.assertNotIn('report', response.context)

    def test_statutory_report_is_restricted_to_finance_roles(self, _overdue):
        user = get_user_model().objects.create_user(username='other-user', password='password', role='employee')
        self.client.force_login(user)
        self.assertEqual(self.client.get(reverse('dashboard:balance_sheet')).status_code, 403)
        self.assertEqual(self.client.get(reverse('dashboard:balance_sheet_pdf')).status_code, 403)

    def test_transactions_combine_existing_records_and_preserve_links(self, _overdue):
        response = self.client.get(reverse('dashboard:transaction_list'))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.context['transactions']), 3)
        self.assertContains(response, 'Rent')
        self.assertContains(response, 'Subscription')
        self.assertContains(response, reverse('dashboard:expense_update', args=[Expense.objects.get(description='Rent').pk]))
        self.assertContains(response, reverse('dashboard:external_detail', args=[ExternalTransaction.objects.get(description='Income').pk]))
        response = self.client.get(reverse('dashboard:transaction_list'), {'source': 'expense'})
        self.assertEqual(len(response.context['transactions']), 1)
        response = self.client.get(reverse('dashboard:transaction_list'), {'search': 'subscription'})
        self.assertEqual(len(response.context['transactions']), 1)

    def test_transactions_paginate_with_source_filter(self, _overdue):
        Expense.objects.bulk_create([
            Expense(category='other', description=f'Test {i}', amount=1)
            for i in range(25)
        ])
        response = self.client.get(reverse('dashboard:transaction_list'), {'source': 'expense'})
        self.assertEqual(response.context['paginator'].count, 26)
        self.assertContains(response, '?source=expense&amp;page=2')
        response = self.client.get(reverse('dashboard:transaction_list'), {'source': 'expense', 'page': 2})
        self.assertEqual(len(response.context['transactions']), 6)
