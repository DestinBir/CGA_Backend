from datetime import date
from decimal import Decimal as D

from django.core.exceptions import PermissionDenied, ValidationError
from django.core.management import call_command
from django.db import transaction
from django.urls import reverse

from apps.accounting import documents, services, statements
from apps.accounting.chart import account
from apps.accounting.models import (
    Account, Budget, BudgetLine, ExchangeRate, FinancialApproval, JournalEntry, JournalLine, PayrollRun, Period,
    Supplier, SupplierBill, TreasuryAccount,
)
from apps.accounting.services import Line
from apps.hr.models import Employee, SalaryRecord
from apps.clients.models import Client
from apps.finance.models import Expense, Invoice, InvoiceLineItem, Payment, Transaction
from apps.internships.models import Department

from .base import ErpTestCase


class LedgerTests(ErpTestCase):
    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        cls.accountant = cls.make_user('cpt', 'finance')
        cls.boss = cls.make_user('boss', 'direction')
        cls.client_record = Client.objects.create(name='Client Ledger', email='c@example.test', phone='+243')

    def entry_data(self, debit='100', credit='100'):
        return {'journal': 'general', 'date': self.today, 'description': 'Test', 'currency': 'USD',
                'rows-TOTAL_FORMS': 2, 'rows-INITIAL_FORMS': 0,
                'rows-0-account': account('571').pk, 'rows-0-debit': debit, 'rows-0-credit': 0,
                'rows-1-account': account('101').pk, 'rows-1-debit': 0, 'rows-1-credit': credit}

    def create_entry(self, **kwargs):
        self.login(self.accountant)
        self.assertSaved(self.client.post(self.url('accounting', 'entries', 'create'), self.entry_data(**kwargs)))
        return JournalEntry.objects.latest('pk')

    def test_entry_goes_from_draft_to_posted_by_another_person(self):
        entry = self.create_entry()
        self.assertEqual(entry.lines.count(), 2)
        self.act('accounting', 'entries', entry, 'submit')
        self.act('accounting', 'entries', entry, 'approve', note='')
        entry.refresh_from_db()
        self.assertEqual(entry.status, 'pending')      # own work
        self.login(self.boss)
        self.act('accounting', 'entries', entry, 'approve', note='ok')
        entry.refresh_from_db()
        self.assertEqual((entry.status, entry.posted_by), ('posted', self.boss))
        self.assertTrue(entry.number)
        self.assertEqual(FinancialApproval.objects.get().decided_by, self.boss)

    def test_unbalanced_entry_cannot_be_submitted_or_posted(self):
        entry = self.create_entry(credit='90')
        self.act('accounting', 'entries', entry, 'submit')
        entry.refresh_from_db()
        self.assertEqual(entry.status, 'draft')
        with self.assertRaises(ValidationError):
            services.post([Line(account('571'), debit=D(10)), Line(account('101'), credit=D(9))], on=self.today,
                          description='x', user=self.admin)
        self.assertFalse(JournalEntry.objects.filter(status='posted').exists())

    def posted(self, amount=50, on=None, **kwargs):
        return services.post([Line(account('571'), debit=D(amount)), Line(account('706'), credit=D(amount))],
                             on=on or self.today, description='Vente', user=self.admin, **kwargs)

    def test_posted_entries_are_immutable_everywhere(self):
        entry = self.posted()
        line = entry.lines.first()
        entry.description = 'autre'
        line.debit = 999
        for attempt in (entry.save, line.save, entry.delete, line.delete, JournalEntry.objects.all().delete,
                        lambda: JournalLine.objects.update(debit=1)):
            with self.assertRaises(ValidationError), transaction.atomic():
                attempt()
        self.login(self.admin)
        self.client.post(self.url('accounting', 'entries', 'update', entry.pk), self.entry_data())
        self.assertEqual(JournalEntry.objects.get(pk=entry.pk).description, 'Vente')

    def test_reversal_cancels_exactly_and_only_once(self):
        ExchangeRate.objects.create(currency='CDF', rate=D('2857.14'), valid_from=self.today)
        entry = self.posted(1000, currency='CDF')
        ExchangeRate.objects.filter().update(rate=D('2500'))
        services.reverse(entry, self.admin, 'erreur')
        self.assertEqual(account('706').balance(), 0)
        with self.assertRaises(ValidationError):
            services.reverse(entry, self.admin, 'encore')

    def test_closed_period_refuses_entries_and_overlap(self):
        period = Period.objects.create(name='Janvier', start_date=date(2026, 1, 1), end_date=date(2026, 1, 31))
        services.close_period(period, self.admin)
        with self.assertRaises(ValidationError):
            self.posted(on=date(2026, 1, 15))
        with self.assertRaises(ValidationError):
            Period(name='x', start_date=date(2026, 1, 20), end_date=date(2026, 2, 5)).full_clean()

    def test_missing_rate_blocks_posting(self):
        with self.assertRaises(ValidationError):
            self.posted(currency='CDF')

    def invoice(self, **extra):
        invoice = Invoice.objects.create(client=self.client_record, amount=D('100'), tax_rate=D('16'), status='sent',
                                         issue_date=self.today, due_date=self.in_days(30), **extra)
        InvoiceLineItem.objects.create(invoice=invoice, libelle='Dev', quantity=3, unit_price=D('33.33'))
        return invoice

    def test_invoice_payment_expense_flow_reconciles(self):
        with self.captureOnCommitCallbacks(execute=True):
            invoice = self.invoice()
        self.assertEqual(JournalEntry.objects.count(), 1)     # one entry although two saves
        self.assertEqual(account('411').balance(), D('115.99'))
        self.assertEqual(account('443').balance(), D('16.00'))
        with self.captureOnCommitCallbacks(execute=True):
            payment = Payment.objects.create(client=self.client_record, invoice=invoice, amount=D('50'),
                                             payment_method='cash', payment_date=self.today)
            Expense.objects.create(category='transport', description='Taxi', amount=D('20'), expense_date=self.today)
        self.assertEqual(account('571').balance(), D('30'))
        self.assertEqual(documents.discrepancies(), [])
        with self.captureOnCommitCallbacks(execute=True):
            payment.amount = D('40')
            payment.save()
        self.assertEqual(account('571').balance(), D('20'))
        with self.captureOnCommitCallbacks(execute=True):
            payment.delete()
        self.assertEqual(account('571').balance(), D('-20'))
        self.assertEqual(documents.discrepancies(), [])
        rows, totals = statements.trial_balance(self.in_days(-5), self.in_days(5))
        self.assertTrue(totals['balanced'])
        sheet = statements.balance_sheet(self.today)
        self.assertTrue(sheet['balanced'])
        self.assertEqual(sheet['result'], D('79.99'))
        self.assertTrue(statements.cash_flow(self.today, self.today)['reconciled'])

    def test_backfill_is_repeatable_and_check_detects_gaps(self):
        self.invoice()      # callbacks not run: as if the document predates the ledger
        self.assertEqual(len(documents.discrepancies()), 1)
        self.assertEqual(documents.sync_all(), (1, []))
        self.assertEqual(documents.sync_all(), (0, []))
        call_command('sync_ledger', '--check', stdout=open('/dev/null', 'w'))

    def test_document_in_closed_period_is_posted_today(self):
        old = date(2025, 3, 10)
        services.close_period(Period.objects.create(name='2025', start_date=date(2025, 1, 1), end_date=date(2025, 12, 31)), self.admin)
        expense = Expense.objects.create(category='rent', description='Loyer', amount=D('10'), expense_date=old)
        self.assertEqual(documents.sync(Expense, expense.pk), 1)
        self.assertEqual(JournalEntry.objects.get().date, self.today)
        self.assertEqual(documents.sync(Expense, expense.pk), 0)

    def test_supplier_invoice_transaction_uses_payables(self):
        item = Transaction.objects.create(description='Hébergement', amount=D('90'), paid_amount=D('30'),
                                          transaction_type='expense', category='supplier_invoice',
                                          ohada_account_code='401', transaction_date=self.today)
        documents.sync(Transaction, item.pk)
        self.assertEqual(account('401').balance(), D('60'))
        self.assertEqual(account('658').balance(), D('90'))
        self.assertEqual(account('521').balance(), D('-30'))

    def test_cdf_payment_keeps_original_amount(self):
        ExchangeRate.objects.create(currency='CDF', rate=D('2800'), valid_from=self.today)
        self.login(self.accountant)
        response = self.client.post(reverse('dashboard:payment_create'), {
            'client': self.client_record.pk, 'original_currency': 'CDF', 'original_amount': '280000',
            'payment_method': 'cash', 'payment_date': self.today, 'debit_account_code': '571', 'credit_account_code': '411'})
        self.assertSaved(response)
        payment = Payment.objects.get()
        self.assertEqual((payment.amount, payment.original_amount, payment.exchange_rate), (D('100'), D('280000'), D('2800')))
        documents.sync(Payment, payment.pk)
        entry = JournalEntry.objects.get()
        self.assertEqual((entry.currency, entry.total), ('CDF', D('280000')))
        self.assertEqual(account('571').balance(), D('100'))

    def test_supplier_bill_with_exchange_difference(self):
        ExchangeRate.objects.create(currency='CDF', rate=D('2000'), valid_from=self.in_days(-20))
        ExchangeRate.objects.create(currency='CDF', rate=D('2500'), valid_from=self.today)
        cash = TreasuryAccount.objects.create(name='Caisse CDF', kind='cash', currency='CDF',
                                              account=Account.objects.create(code='5712', name='Caisse CDF', account_type='asset'))
        bill = SupplierBill.objects.create(
            supplier=Supplier.objects.create(name='SNEL'), bill_number='F1', description='Courant', amount=D('100000'),
            expense_account=account('628'), currency='CDF', bill_date=self.in_days(-10), due_date=self.in_days(5),
            created_by=self.accountant, status='pending')
        with self.assertRaises(PermissionDenied):
            services.approve_bill(bill, self.accountant)
        services.approve_bill(bill, self.boss)
        with self.assertRaises(ValidationError):
            services.pay_bill(bill, self.boss, cash, D('100001'), self.today)
        services.pay_bill(bill, self.boss, cash, D('100000'), self.today)
        bill.refresh_from_db()
        self.assertEqual(bill.status, 'paid')
        self.assertEqual(account('401').balance(), 0)
        self.assertEqual(account('776').balance(), D('10'))    # owed 50 USD, settled with 40
        self.assertEqual(cash.balance, D('-100000'))

    def test_payroll_accrual_payment_and_budget(self):
        department = Department.objects.create(name='Tech')
        employee = Employee.objects.create(first_name='A', last_name='B', department=department, hired_on=date(2025, 1, 1))
        SalaryRecord.objects.create(employee=employee, amount=D('500'), effective_from=date(2025, 1, 1), reason='x')
        budget = Budget.objects.create(name='Tech', department=department, start_date=date(2026, 1, 1),
                                       end_date=date(2026, 12, 31), status='approved')
        BudgetLine.objects.create(budget=budget, account=account('661'), amount=D('1000'))
        payroll = PayrollRun.objects.create(month=date(2026, 3, 1), created_by=self.accountant)
        services.generate_payslips(payroll, self.accountant)
        services.generate_payslips(payroll, self.accountant)
        slip = payroll.payslips.get()
        slip.tax = D('50')
        slip.save()
        services.approve_payroll(payroll, self.boss)
        self.assertEqual((account('422').balance(), account('447').balance()), (D('450'), D('50')))
        bank = TreasuryAccount.objects.create(name='Banque', kind='bank', account=account('521'))
        services.pay_payroll(payroll, self.boss, bank, date(2026, 4, 2))
        self.assertEqual(account('422').balance(), 0)
        self.assertEqual((budget.spent, budget.consumption), (D('500'), 50))

    def test_reports_render_export_and_refuse(self):
        self.posted()
        from apps.reporting.definitions import REPORTS
        self.login(self.accountant)
        for slug, item in REPORTS.items():
            if item.domain == 'finance':
                with self.subTest(slug):
                    self.assertEqual(self.client.get(reverse('reporting:detail', args=[slug])).status_code, 200)
        page = self.client.get(reverse('reporting:detail', args=['general-ledger']), {'account': account('571').pk})
        self.assertContains(page, 'Vente')
        for fmt in ('csv', 'xlsx', 'pdf'):
            self.assertEqual(self.client.get(reverse('reporting:export', args=['profit-and-loss', fmt])).status_code, 200)
        self.login(self.staff)
        self.assertEqual(self.client.get(reverse('reporting:detail', args=['trial-balance'])).status_code, 403)
        self.assertEqual(self.client.get(self.url('accounting', 'entries')).status_code, 403)

    def test_every_accounting_page_renders(self):
        from apps.erp.resource import registry
        self.login(self.admin)
        for (module, slug), resource in registry.items():
            if module == 'accounting':
                with self.subTest(slug):
                    self.assertEqual(self.client.get(resource.url()).status_code, 200)
                    if resource.can_create:
                        self.assertEqual(self.client.get(resource.url('create')).status_code, 200)
