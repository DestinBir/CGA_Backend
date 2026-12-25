from datetime import date, datetime

from django.contrib.auth import get_user_model
from django.test import SimpleTestCase, TestCase
from django.urls import reverse
from django.utils import timezone
from django.utils.translation import override

from apps.clients.models import Client
from apps.dashboard.forms import NewsletterForm, ProjectForm
from apps.finance.forms import ExternalTransactionForm
from apps.finance.models import Expense, Invoice, Payment
from apps.internships.forms import WeeklyReportForm
from apps.projects.models import Project
from apps.website.forms import JobListingForm
from apps.website.models import LegalPage


class DateWidgetTests(SimpleTestCase):
    def test_existing_dates_render_in_html_date_format(self):
        cases = (
            (ProjectForm, 'start_date'),
            (ExternalTransactionForm, 'transaction_date'),
            (WeeklyReportForm, 'week_start'),
            (JobListingForm, 'deadline'),
        )
        with override('fr'):
            for form_class, field in cases:
                with self.subTest(form=form_class.__name__, field=field):
                    form = form_class(initial={field: date(2026, 11, 18)})
                    self.assertIn('value="2026-11-18"', str(form[field]))

    def test_scheduled_datetime_renders_in_html_datetime_format(self):
        scheduled = timezone.make_aware(datetime(2026, 11, 18, 14, 30, 45))
        with override('fr'):
            form = NewsletterForm(initial={'scheduled_at': scheduled})
            self.assertIn('value="2026-11-18T14:30:45"', str(form['scheduled_at']))


class LegalPageTests(TestCase):
    def setUp(self):
        self.active = LegalPage.objects.create(
            title='Notre confidentialité', slug='notre-confidentialite',
            page_type='privacy', content='Contenu public', is_active=True,
        )
        self.inactive = LegalPage.objects.create(
            title='Brouillon juridique', slug='brouillon-juridique',
            page_type='terms', content='Contenu privé', is_active=False,
        )

    def test_footer_links_only_to_active_pages_using_their_slugs(self):
        response = self.client.get(reverse('website:portfolio'))
        self.assertContains(response, reverse('website:legal_page', args=[self.active.slug]))
        self.assertNotContains(response, reverse('website:legal_page', args=[self.inactive.slug]))
        self.assertEqual(self.client.get(reverse('website:legal_page', args=[self.active.slug])).status_code, 200)
        self.assertEqual(self.client.get(reverse('website:legal_page', args=[self.inactive.slug])).status_code, 404)

    def test_dashboard_filters_by_search_and_type(self):
        user = get_user_model().objects.create_user(username='legal-admin', password='password', role='admin')
        self.client.force_login(user)
        response = self.client.get(reverse('dashboard:legal_page_list'), {'search': 'confidentialité', 'page_type': 'privacy'})
        self.assertContains(response, self.active.title)
        self.assertNotContains(response, self.inactive.title)
        self.assertContains(response, 'value="privacy"')

    def test_public_page_shows_company_information_when_present(self):
        self.active.company_name = 'CGA Example'
        self.active.registration_number = 'REG-123'
        self.active.headquarters_address = 'Bukavu'
        self.active.save()
        response = self.client.get(reverse('website:legal_page', args=[self.active.slug]))
        for text in ('CGA Example', 'REG-123', 'Bukavu'):
            self.assertContains(response, text)


class ProjectFinancialRecordsTests(TestCase):
    def setUp(self):
        self.customer = Client.objects.create(
            name='Project client', email='project@example.com', phone='123', contact_person='Contact',
        )
        self.project = Project.objects.create(
            name='Project', client=self.customer, description='Description',
            budget=100, start_date=date(2026, 1, 1), deadline=date(2026, 12, 31),
        )
        invoice = Invoice.objects.create(
            client=self.customer, project=self.project, amount=100,
            issue_date=date(2026, 1, 1), due_date=date(2026, 12, 31),
        )
        self.payment = Payment.objects.create(
            client=self.customer, invoice=invoice, amount=25, payment_method='cash',
        )
        self.expense = Expense.objects.create(
            project=self.project, category='software', description='Project expense', amount=10,
        )
        Expense.objects.create(category='rent', description='Unrelated expense', amount=20)

    def test_only_linked_records_are_shown_to_finance_authorized_project_users(self):
        user = get_user_model().objects.create_user(username='director', password='password', role='direction')
        self.client.force_login(user)
        response = self.client.get(reverse('dashboard:project_detail', args=[self.project.pk]))
        self.assertContains(response, self.payment.invoice.invoice_number)
        self.assertContains(response, 'Project expense')
        self.assertNotContains(response, 'Unrelated expense')
        self.assertEqual(list(response.context['project_payments']), [self.payment])

    def test_project_manager_does_not_receive_financial_records(self):
        user = get_user_model().objects.create_user(username='manager', password='password', role='project_manager')
        self.client.force_login(user)
        # Managers reach only the projects they lead.
        self.assertEqual(self.client.get(reverse('dashboard:project_detail', args=[self.project.pk])).status_code, 404)
        Project.objects.filter(pk=self.project.pk).update(project_manager=user)
        response = self.client.get(reverse('dashboard:project_detail', args=[self.project.pk]))
        self.assertNotContains(response, 'Project expense')
        self.assertNotIn('project_payments', response.context)
