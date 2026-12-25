from datetime import timedelta
from decimal import Decimal as D

from django.core import mail
from django.urls import reverse

from apps.accounts.models import User
from apps.erp import agenda
from apps.notifications import reminders
from apps.notifications.models import NotificationPreference
from apps.reporting.models import DashboardLayout
from apps.reporting.widgets import WIDGETS
from apps.work.models import ProjectTask
from apps.clients.models import Client
from apps.dashboard.models import Notification
from apps.finance.models import Expense, Invoice, Payment
from apps.projects.models import Project

from .base import ErpTestCase


class Base(ErpTestCase):
    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        cls.customer = Client.objects.create(name='Hôpital', email='h@example.test', phone='1', status='active')
        cls.lead = cls.make_user('lead', 'project_manager')
        cls.project = Project.objects.create(name='Alpha', client=cls.customer, description='x', budget=100, status='active',
                                             start_date=cls.today, deadline=cls.today - timedelta(days=1), project_manager=cls.lead)


class DashboardTests(Base):
    def widgets(self, user, **query):
        self.login(user)
        response = self.client.get(reverse('dashboard:home'), query)
        self.assertEqual(response.status_code, 200)
        return response, {s.widget.slug: s.data for s in response.context['stats'] + response.context['lists']}

    def test_figures_come_from_the_records_and_agree_with_the_ledger(self):
        with self.captureOnCommitCallbacks(execute=True):
            invoice = Invoice.objects.create(client=self.customer, project=self.project, amount=D('500'), status='sent',
                                             issue_date=self.today, due_date=self.today + timedelta(days=20))
            Payment.objects.create(client=self.customer, invoice=invoice, amount=D('200'), payment_method='cash', payment_date=self.today)
            Expense.objects.create(category='rent', description='Loyer', amount=D('50'), expense_date=self.today)
        response, data = self.widgets(self.admin)
        self.assertEqual({w.slug for w in WIDGETS.values()} - set(data) - {'financial-trend', 'cash-trend', 'pipeline'}, set())
        self.assertEqual(data['income']['value'], D('500'))
        self.assertEqual(data['expenditure']['value'], D('50'))
        self.assertEqual(data['cash-flow']['value'], D('150'))
        self.assertEqual(data['receivables']['value'], D('300'))
        self.assertEqual((data['active-projects']['value'], data['active-projects']['alert']), (1, True))
        for item in data.values():
            if item['url']:
                with self.subTest(item['url']):
                    self.assertEqual(self.client.get(item['url']).status_code, 200)
        _, before = self.widgets(self.admin, period='custom', start='2020-01-01', end='2020-01-31')
        self.assertEqual(before['income']['value'], 0)

    def test_widgets_follow_permissions(self):
        _, data = self.widgets(self.staff)
        self.assertFalse({'income', 'cash-flow', 'employees', 'receivables', 'messages'} & set(data))
        response, data = self.widgets(self.lead)
        self.assertIn('active-projects', data)
        self.assertNotIn('income', data)
        self.assertNotContains(response, 'Encaissements mensuels')

    def test_layout_is_personal_and_cannot_add_a_forbidden_widget(self):
        self.login(self.lead)
        self.client.post(reverse('dashboard:layout'), {'order': ['income', 'deadlines', 'active-projects', 'clients'], 'on': ['income', 'deadlines', 'active-projects']})
        _, data = self.widgets(self.lead)
        self.assertNotIn('clients', data)
        self.assertNotIn('income', data)
        self.assertEqual([i['slug'] for i in DashboardLayout.objects.get().widgets if i['slug'] == 'income'], [])
        self.client.post(reverse('dashboard:layout'), {'reset': '1'})
        self.assertFalse(DashboardLayout.objects.exists())

    def test_every_role_opens_home_and_agenda(self):
        for slug, _label in User.ROLE_CHOICES:
            user = self.make_user(f'r-{slug}', slug)
            with self.subTest(slug):
                self.widgets(user)
                self.assertEqual(self.client.get(reverse('erp:agenda')).status_code, 200)
                self.assertEqual(self.client.get(reverse('erp:notification_preferences')).status_code, 200)

    def test_agenda_keeps_to_visible_records(self):
        other = self.make_user('other', 'project_manager')
        span = self.today - timedelta(days=5), self.today + timedelta(days=5)
        self.assertEqual([d.object for d in agenda.deadlines(*span, self.lead)], [self.project])
        self.assertEqual(agenda.deadlines(*span, other), [])


class ReminderTests(Base):
    def test_each_stage_is_sent_once_and_by_the_chosen_channel(self):
        ProjectTask.objects.create(project=self.project, title='Livrer', assignee=self.staff, due_date=self.today + timedelta(days=5))
        NotificationPreference.objects.create(user=self.staff, category='project', in_app=True, email=True)
        with self.captureOnCommitCallbacks(execute=True):
            reminders.run()
        reminders.run()
        self.assertEqual(Notification.objects.filter(user=self.staff).count(), 1)
        self.assertEqual([m.to for m in mail.outbox], [[self.staff.email]])
        self.assertEqual(Notification.objects.filter(user=self.lead, title__contains='en retard').count(), 1)
        reminders.run(self.today + timedelta(days=5))
        self.assertEqual(Notification.objects.filter(user=self.staff).count(), 2)

    def test_many_items_make_one_message(self):
        for n in range(4):
            ProjectTask.objects.create(project=self.project, title=f'T{n}', assignee=self.staff, due_date=self.today)
        reminders.run()
        self.assertIn('4 éléments', Notification.objects.get(user=self.staff).title)

    def test_preferences_page_saves(self):
        self.login(self.staff)
        self.client.post(reverse('erp:notification_preferences'), {'project-email': 'on'})
        saved = NotificationPreference.objects.get(user=self.staff, category='project')
        self.assertEqual((saved.in_app, saved.email), (False, True))
        reminders.run()
        self.assertFalse(Notification.objects.filter(user=self.staff).exists())
