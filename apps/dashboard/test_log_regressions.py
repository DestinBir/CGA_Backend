from datetime import timedelta
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core import mail
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from apps.clients.models import Client
from apps.core.status import InvoiceStatus
from apps.dashboard.models import Notification
from apps.finance.models import Expense, Invoice, Payment, Proforma
from apps.finance.services import InvoiceService


@override_settings(EMAIL_BACKEND='django.core.mail.backends.locmem.EmailBackend')
class LoggedErrorRegressionTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(
            username='finance-admin', password='password', role='admin'
        )
        self.other_user = get_user_model().objects.create_user(
            username='other-user', password='password', role='employee'
        )
        self.client.force_login(self.user)
        self.customer = Client.objects.create(
            name='Test client', email='client@example.com', phone='123',
            contact_person='Contact',
        )
        self.invoice = Invoice.objects.create(
            client=self.customer, amount=Decimal('100'),
            due_date=timezone.localdate() + timedelta(days=30),
            status=InvoiceStatus.SENT,
        )
        self.payment = Payment.objects.create(
            client=self.customer, invoice=self.invoice, amount=Decimal('100'),
            payment_method='cash',
        )
        self.expense = Expense.objects.create(
            category='other', description='Test expense', amount=Decimal('20'),
            expense_date=timezone.localdate(),
        )
        mail.outbox.clear()

    def test_dashboard_pages_render_with_existing_records(self):
        Notification.objects.create(user=self.user, title='Message', message='Test', notification_type='general')
        for name, args in (
            ('dashboard:home', ()),
            ('dashboard:finance_overview', ()),
            ('dashboard:payment_list', ()),
            ('dashboard:payment_detail', (self.payment.pk,)),
            ('dashboard:payment_update', (self.payment.pk,)),
            ('dashboard:expense_list', ()),
            ('dashboard:expense_update', (self.expense.pk,)),
            ('dashboard:invoice_detail', (self.invoice.pk,)),
            ('dashboard:notifications', ()),
        ):
            with self.subTest(name=name):
                self.assertEqual(self.client.get(reverse(name, args=args)).status_code, 200)

    def test_payment_reassignment_updates_both_invoices(self):
        other_invoice = Invoice.objects.create(
            client=self.customer, amount=Decimal('200'),
            due_date=timezone.localdate() + timedelta(days=30),
            status=InvoiceStatus.SENT,
        )
        response = self.client.post(reverse('dashboard:payment_update', args=[self.payment.pk]), {
            'client': self.customer.pk,
            'invoice': other_invoice.pk,
            'amount': '100.00',
            'payment_method': 'cash',
            'payment_date': timezone.localdate().isoformat(),
            'debit_account_code': self.payment.debit_account_code,
            'credit_account_code': self.payment.credit_account_code,
        })
        self.assertEqual(response.status_code, 302)
        self.payment.refresh_from_db()
        self.invoice.refresh_from_db()
        other_invoice.refresh_from_db()
        self.assertEqual(self.payment.invoice_id, other_invoice.pk)
        self.assertEqual(self.invoice.status, InvoiceStatus.SENT)
        self.assertEqual(other_invoice.status, InvoiceStatus.PARTIALLY_PAID)

    def test_payment_and_expense_deletion(self):
        self.assertEqual(self.client.post(reverse('dashboard:payment_delete', args=[self.payment.pk])).status_code, 302)
        self.invoice.refresh_from_db()
        self.assertEqual(self.invoice.status, InvoiceStatus.SENT)
        self.assertEqual(self.client.post(reverse('dashboard:expense_delete', args=[self.expense.pk])).status_code, 302)
        self.assertFalse(Expense.objects.filter(pk=self.expense.pk).exists())

    def test_invalid_payment_amount_returns_form_error(self):
        response = self.client.post(reverse('dashboard:payment_update', args=[self.payment.pk]), {
            'client': self.customer.pk,
            'invoice': self.invoice.pk,
            'amount': '',
            'payment_method': 'cash',
            'payment_date': timezone.localdate().isoformat(),
            'credit_account_code': self.payment.credit_account_code,
        })
        self.assertEqual(response.status_code, 200)
        self.assertIn('amount', response.context['form'].errors)
        self.payment.refresh_from_db()
        self.assertEqual(self.payment.amount, Decimal('100'))

    def test_notifications_actions_are_owned_and_post_only(self):
        own = Notification.objects.create(user=self.user, title='Own', message='Test', notification_type='general')
        foreign = Notification.objects.create(user=self.other_user, title='Other', message='Test', notification_type='general')
        bulk_read = reverse('dashboard:notification_bulk_mark_read')
        self.assertEqual(self.client.get(bulk_read).status_code, 405)
        self.client.post(bulk_read, {'selected_ids': [own.pk, foreign.pk]})
        own.refresh_from_db()
        foreign.refresh_from_db()
        self.assertTrue(own.is_read)
        self.assertFalse(foreign.is_read)
        self.client.post(reverse('dashboard:notification_bulk_delete'), {'selected_ids': [own.pk, foreign.pk]})
        self.assertFalse(Notification.objects.filter(pk=own.pk).exists())
        self.assertTrue(Notification.objects.filter(pk=foreign.pk).exists())
        self.client.post(reverse('dashboard:mark_all_notifications_read'))
        foreign.refresh_from_db()
        self.assertFalse(foreign.is_read)

    def test_finance_actions_deny_other_roles(self):
        self.client.force_login(self.other_user)
        for name, pk in (
            ('dashboard:payment_update', self.payment.pk),
            ('dashboard:payment_delete', self.payment.pk),
            ('dashboard:expense_update', self.expense.pk),
            ('dashboard:expense_delete', self.expense.pk),
            ('dashboard:invoice_send', self.invoice.pk),
        ):
            with self.subTest(name=name):
                self.assertRedirects(
                    self.client.post(reverse(name, args=[pk])),
                    reverse('dashboard:home'),
                    fetch_redirect_response=False,
                )
        self.assertTrue(Payment.objects.filter(pk=self.payment.pk).exists())
        self.assertTrue(Expense.objects.filter(pk=self.expense.pk).exists())

    def test_invoice_send_does_not_attach_html_as_pdf(self):
        with patch('apps.finance.pdf_service.InvoicePDFGenerator.generate_invoice_pdf', return_value=b'<html>not a PDF</html>'):
            response = self.client.post(reverse('dashboard:invoice_send', args=[self.invoice.pk]))
        self.assertEqual(response.status_code, 302)
        self.assertEqual(len(mail.outbox), 0)
        self.invoice.refresh_from_db()
        self.assertIsNone(self.invoice.sent_date)

    def test_invoice_send_success(self):
        with patch('apps.finance.pdf_service.InvoicePDFGenerator.generate_invoice_pdf', return_value=b'%PDF-1.4 test'):
            success, _ = InvoiceService.send_invoice_to_client(self.invoice)
        self.assertTrue(success)
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].attachments[0].mimetype, 'application/pdf')

    def test_incompatible_pango_returns_html_for_invoice_and_proforma(self):
        proforma = Proforma.objects.create(
            client=self.customer, amount=Decimal('100'),
            expiry_date=timezone.localdate() + timedelta(days=30),
        )
        broken_weasyprint = SimpleNamespace(HTML=lambda **kwargs: (_ for _ in ()).throw(
            AttributeError("undefined symbol: pango_context_set_round_glyph_positions")
        ))
        with patch.dict('sys.modules', {'weasyprint': broken_weasyprint}):
            for name, pk in (('dashboard:invoice_pdf', self.invoice.pk), ('dashboard:proforma_pdf', proforma.pk)):
                with self.subTest(name=name), self.assertLogs('apps.dashboard.views', level='WARNING'):
                    response = self.client.get(reverse(name, args=[pk]))
                    self.assertEqual(response.status_code, 200)
                    self.assertTrue(response['Content-Type'].startswith('text/html'))
                    self.assertContains(response, 'Le PDF est indisponible.')
