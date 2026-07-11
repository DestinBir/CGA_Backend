from decimal import Decimal
from datetime import date, timedelta

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from finance.models import Expense

User = get_user_model()


class ExpenseViewTestMixin:
    def setUp(self):
        self.user = User.objects.create_user(
            username='testuser', password='pass12345', role='finance'
        )
        self.expense = Expense.objects.create(
            category='software', description='Test License',
            amount=Decimal('250.00'), recorded_by=self.user,
        )
        self.client.force_login(self.user)


class ExpenseListViewTests(ExpenseViewTestMixin, TestCase):
    def test_list_requires_login(self):
        self.client.logout()
        response = self.client.get(reverse('finance:expense_list'))
        self.assertEqual(response.status_code, 302)

    def test_list_returns_200(self):
        response = self.client.get(reverse('finance:expense_list'))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Test License')

    def test_category_filter(self):
        response = self.client.get(reverse('finance:expense_list') + '?category=software')
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Test License')

    def test_search_filter(self):
        response = self.client.get(reverse('finance:expense_list') + '?search=License')
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Test License')


class ExpenseCreateViewTests(ExpenseViewTestMixin, TestCase):
    def test_create_returns_form(self):
        response = self.client.get(reverse('finance:expense_create'))
        self.assertEqual(response.status_code, 200)

    def test_create_post(self):
        response = self.client.post(reverse('finance:expense_create'), {
            'category': 'rent',
            'description': 'Office Rent',
            'amount': '1500.00',
            'expense_date': '2026-01-01',
        })
        self.assertEqual(response.status_code, 302)
        self.assertTrue(Expense.objects.filter(description='Office Rent').exists())


class ExpenseUpdateViewTests(ExpenseViewTestMixin, TestCase):
    def test_update_returns_form(self):
        response = self.client.get(reverse('finance:expense_edit', kwargs={'pk': self.expense.pk}))
        self.assertEqual(response.status_code, 200)

    def test_update_post(self):
        response = self.client.post(reverse('finance:expense_edit', kwargs={'pk': self.expense.pk}), {
            'category': 'software',
            'description': 'Updated License',
            'amount': '300.00',
            'expense_date': '2026-01-01',
        })
        self.assertEqual(response.status_code, 302)
        self.expense.refresh_from_db()
        self.assertEqual(self.expense.description, 'Updated License')
        self.assertEqual(self.expense.amount, Decimal('300.00'))


class ExpenseDeleteViewTests(ExpenseViewTestMixin, TestCase):
    def test_delete_post(self):
        response = self.client.post(reverse('finance:expense_delete', kwargs={'pk': self.expense.pk}))
        self.assertEqual(response.status_code, 302)
        self.assertFalse(Expense.objects.filter(pk=self.expense.pk).exists())


class InvoiceDeleteViewTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username='testuser', password='pass12345', role='finance'
        )
        self.client.force_login(self.user)
        from clients.models import Client
        self.client_obj = Client.objects.create(
            name='Test Client', email='test@test.com', phone='+243000',
            contact_person='Test', created_by=self.user,
        )
        from finance.models import Invoice
        self.invoice = Invoice.objects.create(
            client=self.client_obj, amount=Decimal('1000.00'),
            tax_rate=0, status='draft', created_by=self.user,
            due_date=date.today() + timedelta(days=30),
        )

    def test_delete_post(self):
        from finance.models import Invoice
        response = self.client.post(reverse('finance:invoice_delete', kwargs={'pk': self.invoice.pk}))
        self.assertEqual(response.status_code, 302)
        self.assertFalse(Invoice.objects.filter(pk=self.invoice.pk).exists())
