from datetime import date, timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from apps.clients.models import Client
from apps.finance.models import Invoice
from apps.projects.models import Project

from .models import Cohort, Founder, FundingRound, Startup, StartupKPI, StartupMilestone

User = get_user_model()


class StartupTestBase(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username='boss', password='pass12345', role='direction')
        self.client.force_login(self.user)
        self.cohort = Cohort.objects.create(name='Cohorte 2026', start_date=date(2026, 1, 1))
        self.startup = Startup.objects.create(name='Kivu Pay', status='incubating', cohort=self.cohort,
                                              equity_percent=Decimal('10'))


class StartupModelTests(StartupTestBase):
    def test_slug_is_unique(self):
        other = Startup.objects.create(name='Kivu Pay')
        self.assertEqual(self.startup.slug, 'kivu-pay')
        self.assertEqual(other.slug, 'kivu-pay-2')

    def test_kpi_runway_and_month_normalisation(self):
        kpi = StartupKPI.objects.create(startup=self.startup, period=date(2026, 3, 17), revenue=Decimal('1000'),
                                        expenses=Decimal('3000'), cash_balance=Decimal('10000'))
        self.assertEqual(kpi.period, date(2026, 3, 1))
        self.assertEqual(kpi.net_burn, Decimal('2000'))
        self.assertEqual(kpi.runway_months, Decimal('5.0'))

    def test_profitable_month_has_no_runway(self):
        kpi = StartupKPI(startup=self.startup, period=date(2026, 3, 1), revenue=Decimal('5'), expenses=Decimal('1'))
        self.assertIsNone(kpi.runway_months)

    def test_stake_value_uses_last_closed_valuation(self):
        FundingRound.objects.create(startup=self.startup, amount=Decimal('50000'), status='closed',
                                    post_money_valuation=Decimal('500000'), date=date(2026, 2, 1))
        FundingRound.objects.create(startup=self.startup, amount=Decimal('1'), status='planned',
                                    post_money_valuation=Decimal('9999999'), date=date(2026, 6, 1))
        self.assertEqual(self.startup.stake_value, Decimal('50000.00'))
        self.assertEqual(self.startup.total_raised, Decimal('50000'))

    def test_milestone_completion_date_follows_status(self):
        m = StartupMilestone.objects.create(startup=self.startup, title='MVP', status='done')
        self.assertIsNotNone(m.completed_date)
        m.status = 'in_progress'
        m.save()
        self.assertIsNone(m.completed_date)
        self.assertEqual(self.startup.milestone_progress, 0)


class StartupViewTests(StartupTestBase):
    def test_access_restricted_by_role(self):
        finance_user = User.objects.create_user(username='fin', password='pass12345', role='finance')
        self.client.force_login(finance_user)
        response = self.client.get(reverse('startups:list'))
        self.assertRedirects(response, reverse('dashboard:home'), fetch_redirect_response=False)

    def test_anonymous_is_rejected(self):
        self.client.logout()
        self.assertEqual(self.client.get(reverse('startups:list')).status_code, 302)

    def test_list_detail_and_filters(self):
        response = self.client.get(reverse('startups:list'), {'status': 'incubating', 'q': 'kivu'})
        self.assertContains(response, 'Kivu Pay')
        response = self.client.get(reverse('startups:list'), {'status': 'closed'})
        self.assertNotContains(response, 'Kivu Pay</a>')
        self.assertEqual(self.client.get(self.startup.get_absolute_url()).status_code, 200)
        self.assertEqual(self.client.get(reverse('startups:cohort_list')).status_code, 200)

    def test_create_startup(self):
        response = self.client.post(reverse('startups:create'), {
            'name': 'Agro Link', 'relationship': 'owned', 'status': 'incubating', 'stage': 'mvp',
            'health': 'on_track', 'team_size': 3, 'equity_percent': '51', 'cga_investment': '2000',
            'currency': 'USD', 'country': 'RD Congo', 'city': 'Bukavu',
        })
        startup = Startup.objects.get(name='Agro Link')
        self.assertRedirects(response, startup.get_absolute_url(), fetch_redirect_response=False)
        self.assertEqual(startup.created_by, self.user)

    def test_child_records_crud(self):
        url = reverse('startups:child_create', args=[self.startup.pk, 'founder'])
        self.client.post(url, {'full_name': 'Amani B.', 'role': 'CEO'})
        founder = Founder.objects.get(startup=self.startup)
        self.client.post(reverse('startups:child_update', args=[self.startup.pk, 'founder', founder.pk]),
                         {'full_name': 'Amani Baseme', 'role': 'CEO'})
        founder.refresh_from_db()
        self.assertEqual(founder.full_name, 'Amani Baseme')
        self.client.post(reverse('startups:child_delete', args=[self.startup.pk, 'founder', founder.pk]))
        self.assertFalse(Founder.objects.exists())

    def test_child_of_other_startup_is_not_reachable(self):
        other = Startup.objects.create(name='Other')
        founder = Founder.objects.create(startup=other, full_name='X')
        response = self.client.post(reverse('startups:child_delete', args=[self.startup.pk, 'founder', founder.pk]))
        self.assertEqual(response.status_code, 404)
        self.assertTrue(Founder.objects.filter(pk=founder.pk).exists())

    def test_unknown_kind_is_404(self):
        response = self.client.get(reverse('startups:child_create', args=[self.startup.pk, 'nope']))
        self.assertEqual(response.status_code, 404)

    def test_duplicate_kpi_month_is_a_form_error(self):
        StartupKPI.objects.create(startup=self.startup, period=date(2026, 3, 1))
        response = self.client.post(reverse('startups:child_create', args=[self.startup.pk, 'kpi']), {
            'period': '2026-03-20', 'revenue': '0', 'expenses': '0', 'cash_balance': '0',
            'customers': 0, 'active_users': 0, 'headcount': 0,
        })
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'existent déjà')
        self.assertEqual(StartupKPI.objects.count(), 1)

    def test_session_requires_a_mentor(self):
        response = self.client.post(reverse('startups:child_create', args=[self.startup.pk, 'session']), {
            'date': '2026-03-01', 'topic': 'Pricing', 'duration_minutes': 60,
        })
        self.assertContains(response, 'Indiquez un mentor')

    def test_deleting_cohort_keeps_startups(self):
        self.client.post(reverse('startups:cohort_delete', args=[self.cohort.pk]))
        self.startup.refresh_from_db()
        self.assertIsNone(self.startup.cohort)

    def test_missing_kpi_counter(self):
        response = self.client.get(reverse('startups:list'))
        self.assertEqual(response.context['stats']['missing_kpis'], 1)
        last_month = (date.today().replace(day=1) - timedelta(days=1))
        StartupKPI.objects.create(startup=self.startup, period=last_month)
        response = self.client.get(reverse('startups:list'))
        self.assertEqual(response.context['stats']['missing_kpis'], 0)


class ClientHistoryProtectionTests(TestCase):
    """Deleting a client must never wipe invoices, payments or projects."""

    def setUp(self):
        self.user = User.objects.create_user(username='admin', password='pass12345', role='admin')
        self.client.force_login(self.user)
        self.customer = Client.objects.create(name='Client A', email='a@example.com', created_by=self.user)
        self.invoice = Invoice.objects.create(client=self.customer, amount=Decimal('100'),
                                              due_date=date.today() + timedelta(days=30))

    def test_dashboard_delete_is_refused_and_invoice_kept(self):
        response = self.client.post(reverse('dashboard:client_delete', args=[self.customer.pk]), follow=True)
        self.assertTrue(Client.objects.filter(pk=self.customer.pk).exists())
        self.assertTrue(Invoice.objects.filter(pk=self.invoice.pk).exists())
        self.assertContains(response, 'Suppression impossible')

    def test_crm_delete_is_refused(self):
        self.client.post(reverse('clients:delete', args=[self.customer.pk]))
        self.assertTrue(Client.objects.filter(pk=self.customer.pk).exists())

    def test_client_with_project_is_protected(self):
        self.invoice.delete()
        Project.objects.create(name='P', client=self.customer, description='d', budget=Decimal('1'),
                               start_date=date.today(), deadline=date.today())
        self.client.post(reverse('dashboard:client_delete', args=[self.customer.pk]))
        self.assertTrue(Client.objects.filter(pk=self.customer.pk).exists())

    def test_client_without_history_can_still_be_deleted(self):
        self.invoice.delete()
        self.client.post(reverse('dashboard:client_delete', args=[self.customer.pk]))
        self.assertFalse(Client.objects.filter(pk=self.customer.pk).exists())
