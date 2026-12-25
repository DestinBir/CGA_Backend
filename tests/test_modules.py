"""Business rules of projects, products, subscriptions, CRM, training, stages, documents and campaigns."""
from datetime import date, timedelta
from decimal import Decimal as D

from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import override_settings
from django.urls import reverse
from django.utils import timezone

from apps.accounting.models import ExchangeRate
from apps.communications import services as mailing
from apps.communications.models import Audience, ConsentRecord, Suppression
from apps.crm import services as crm
from apps.crm.models import Lead, Opportunity
from apps.documents.models import Document, DocumentCategory
from apps.erp.resource import registry
from apps.interns.models import CohortMember, InternAttendance, InternshipCohort
from apps.products.models import Environment, Product, Release
from apps.products.services import publish_release
from apps.subscriptions import services as billing
from apps.subscriptions.models import Customer, Plan, Subscription, SubscriptionInvoice, UsageRecord
from apps.training import services as training
from apps.training.models import Assessment, AssessmentResult, CertificateTemplate, Course, Enrollment, Participant, Program, TrainingCohort
from apps.work.models import ProjectTask, TimeEntry
from apps.clients.models import Client
from apps.finance.models import Invoice, Payment
from apps.internships.models import Department, Intern, Internship, InternshipCategory
from apps.projects.models import Project
from apps.website.models import Contact, Newsletter, NewsletterSubscription

from .base import ErpTestCase


class EveryPageTests(ErpTestCase):
    def test_lists_forms_boards_calendars_and_exports_open(self):
        self.login(self.admin)
        for resource in registry.values():
            with self.subTest(f'{resource.module}/{resource.slug}'):
                names = ['list'] + (['create'] if resource.can_create else []) + (['board'] if resource.board_field else []) + (['calendar'] if resource.calendar_field else [])
                for name in names:
                    self.assertEqual(self.client.get(resource.url(name)).status_code, 200, name)
                self.assertEqual(self.client.get(resource.url('list'), {'q': 'a', 'sort': resource.list_display[0] if isinstance(resource.list_display[0], str) else ''}).status_code, 200)
                self.assertEqual(self.client.get(resource.url('export', 'csv')).status_code, 200)

    def test_every_report_opens_and_exports(self):
        from apps.reporting.definitions import REPORTS
        self.login(self.admin)
        for slug in REPORTS:
            with self.subTest(slug):
                self.assertEqual(self.client.get(reverse('reporting:detail', args=[slug])).status_code, 200)
                self.assertEqual(self.client.get(reverse('reporting:export', args=[slug, 'csv'])).status_code, 200)

    def test_nobody_without_permission_reaches_any_module(self):
        outsider = self.make_user('outsider', 'internship')
        self.login(outsider)
        for resource in registry.values():
            with self.subTest(f'{resource.module}/{resource.slug}'):
                self.assertEqual(self.client.get(resource.url()).status_code, 403)
                self.assertEqual(self.client.get(resource.url('export', 'csv')).status_code, 403)
        self.client.logout()
        self.assertEqual(self.client.get(self.url('projects', 'tasks')).status_code, 302)


class ProjectTests(ErpTestCase):
    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        cls.lead = cls.make_user('pm1', 'project_manager')
        cls.other = cls.make_user('pm2', 'project_manager')
        cls.record = Client.objects.create(name='C', email='c@example.test', phone='1')
        make = lambda name, pm: Project.objects.create(name=name, client=cls.record, description='x', budget=100, start_date=cls.today,
                                                       deadline=cls.today + timedelta(days=9), project_manager=pm)
        cls.mine, cls.theirs = make('Alpha', cls.lead), make('Beta', cls.other)
        cls.mine.team_members.add(cls.staff)

    def task(self, title='T', project=None, **extra):
        return ProjectTask.objects.create(project=project or self.mine, title=title, **extra)

    def test_manager_reaches_only_own_projects_everywhere(self):
        self.login(self.lead)
        for name in ('dashboard:project_detail', 'dashboard:project_update', 'dashboard:project_delete', 'projects:detail', 'projects:edit', 'projects:delete'):
            with self.subTest(name):
                self.assertEqual(self.client.get(reverse(name, args=[self.mine.pk])).status_code, 200)
                self.assertEqual(self.client.get(reverse(name, args=[self.theirs.pk])).status_code, 404)
        self.assertNotContains(self.client.get(reverse('dashboard:project_list')), 'Beta')
        self.assertEqual(self.client.get(self.url('projects', 'projects', 'detail', self.theirs.pk)).status_code, 404)
        response = self.client.post(self.url('projects', 'tasks', 'create'), {'project': self.theirs.pk, 'title': 'x', 'status': 'todo', 'priority': 'low'})
        self.assertEqual(response.status_code, 200)
        self.assertFalse(ProjectTask.objects.exists())

    def test_member_updates_task_but_not_project(self):
        task = self.task(assignee=self.staff)
        self.login(self.staff)
        self.assertEqual(self.client.post(self.url('projects', 'tasks', 'move', task.pk), {'value': 'done'}).status_code, 204)
        self.mine.refresh_from_db()
        self.assertEqual(self.mine.progress_percent, 100)
        self.assertEqual(self.client.get(self.url('projects', 'projects', 'update', self.mine.pk)).status_code, 403)

    def test_dependencies_block_completion_and_loops(self):
        from apps.work import services
        first, second = self.task('A'), self.task('B')
        second.depends_on.add(first)
        with self.assertRaises(ValidationError):
            services.move_task(second, 'done', self.lead)
        first.depends_on.add(second)
        with self.assertRaises(ValidationError):
            services.check_dependencies(first)

    def test_time_is_reviewed_by_the_manager_of_the_project(self):
        self.login(self.staff)
        data = {'project': self.mine.pk, 'date': self.today, 'hours': '5', 'note': 'dev', 'is_billable': 'on'}
        self.assertSaved(self.client.post(self.url('projects', 'time', 'create'), data))
        entry = TimeEntry.objects.get()
        self.assertEqual(entry.user, self.staff)
        self.client.post(self.url('projects', 'time', 'create'), {**data, 'hours': '20'})
        self.assertEqual(TimeEntry.objects.count(), 1)
        for person, expected in ((self.other, 'submitted'), (self.lead, 'approved')):
            self.login(person)
            self.act('projects', 'time', entry, 'approve')
            entry.refresh_from_db()
            self.assertEqual(entry.status, expected)


class SubscriptionTests(ErpTestCase):
    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        cls.record = Client.objects.create(name='Hôpital', email='h@example.test', phone='1')
        cls.atlas = Product.objects.create(name='ATLAS', slug='atlas')
        cls.school = Product.objects.create(name='B-Shule', slug='b-shule', legal_entity='separate', entity_name='B-Shule SARL')

    def subscribe(self, product, start=None, quantity=1, **plan):
        plan = Plan.objects.create(product=product, name=f'P{Plan.objects.count()}', **{'price': D('50'), **plan})
        customer = Customer.objects.create(product=product, name=f'C{Customer.objects.count()}', client=self.record if product.in_cga_books else None)
        return Subscription.objects.create(customer=customer, plan=plan, start_date=start or self.today, quantity=quantity)

    def test_cga_product_is_billed_in_cga_books_and_separate_entity_is_not(self):
        own, separate = self.subscribe(self.atlas), self.subscribe(self.school, billing_model='per_unit', unit_label='élève', quantity=300, price=D('2'))
        billing.activate(own, self.admin)
        billing.activate(separate, self.admin)
        self.assertEqual(Invoice.objects.count(), 1)
        invoice = separate.invoices.get()
        self.assertEqual((invoice.amount, invoice.finance_invoice), (D('600'), None))
        billing.record_payment(invoice, self.admin, D('600'), 'cash', self.today)
        self.assertEqual(Payment.objects.count(), 0)
        billing.record_payment(own.invoices.get(), self.admin, D('50'), 'cash', self.today)
        self.assertEqual(Invoice.objects.get().status, 'paid')
        with self.assertRaises(ValidationError):
            Customer(product=self.atlas, name='x').full_clean()

    def test_renewal_catches_up_once_and_keeps_anchor_day(self):
        item = self.subscribe(self.atlas, start=date(2026, 1, 31))
        billing.activate(item, self.admin)
        self.assertEqual(item.period_end, date(2026, 2, 27))
        billing.process_due(date(2026, 4, 2))
        item.refresh_from_db()
        self.assertEqual(item.period_end, date(2026, 4, 29))
        self.assertEqual(item.invoices.count(), 3)
        billing.process_due(date(2026, 4, 2))
        self.assertEqual(item.invoices.count(), 3)

    def test_late_payment_suspends_then_payment_restores(self):
        item = self.subscribe(self.atlas)
        billing.activate(item, self.admin)
        SubscriptionInvoice.objects.update(due_date=self.in_days(-20))
        billing.process_due()
        item.refresh_from_db()
        self.assertEqual(item.status, 'suspended')
        billing.record_payment(item.invoices.get(), self.admin, D('50'), 'cash', self.today)
        item.refresh_from_db()
        self.assertEqual(item.status, 'active')

    def test_price_agreed_survives_plan_change_and_usage_is_billed_once(self):
        item = self.subscribe(self.atlas)
        billing.activate(item, self.admin)
        Plan.objects.filter(pk=item.plan_id).update(price=D('99'))
        item.refresh_from_db()
        self.assertEqual(item.price, D('50'))
        usage = self.subscribe(self.atlas, billing_model='usage', unit_label='SMS', price=D('0.10'), base_fee=D('5'), included_units=100)
        billing.activate(usage, self.admin)
        self.assertFalse(usage.invoices.exists())
        UsageRecord.objects.create(subscription=usage, quantity=250, date=self.today)
        billing.renew(usage, self.admin)
        self.assertEqual(usage.invoices.get().amount, D('20.00'))
        self.assertFalse(usage.usage.filter(billed_in=None).exists())

    def test_cdf_subscription_paid_after_rate_change_closes_invoice(self):
        ExchangeRate.objects.create(currency='CDF', rate=2000, valid_from=self.in_days(-5))
        item = self.subscribe(self.atlas, price=D('100000'), currency='CDF')
        billing.activate(item, self.admin)
        ExchangeRate.objects.create(currency='CDF', rate=2500, valid_from=self.today + timedelta(days=1))
        billing.record_payment(item.invoices.get(), self.admin, D('100000'), 'cash', self.today + timedelta(days=1))
        self.assertEqual(Invoice.objects.get().status, 'paid')
        self.assertEqual(Payment.objects.get().original_amount, D('100000'))

    def test_cancellation_waits_for_the_end_of_the_period(self):
        item = self.subscribe(self.atlas)
        billing.activate(item, self.admin)
        billing.cancel(item, self.admin, 'budget')
        self.assertEqual(item.status, 'active')
        billing.process_due(item.period_end + timedelta(days=1))
        item.refresh_from_db()
        self.assertEqual((item.status, item.invoices.count()), ('cancelled', 1))

    def test_release_reaches_production_and_locks(self):
        release = Release.objects.create(product=self.atlas, version='1.0')
        environment = Environment.objects.create(product=self.atlas, kind='production')
        publish_release(release, self.admin)
        environment.refresh_from_db()
        self.assertEqual(environment.release, release)
        self.assertEqual(Product.objects.get(pk=self.atlas.pk).lifecycle, 'production')


class CrmTests(ErpTestCase):
    def test_site_message_becomes_lead_then_client(self):
        contact = Contact.objects.create(name='Amina', email='a@example.test', subject='ERP', message='Bonjour')
        contact.save()
        lead = Lead.objects.get()
        lead.company = 'Clinique'
        lead.save()
        crm.convert_lead(lead, self.admin, 'ERP Clinique', D('5000'))
        opportunity = Opportunity.objects.get()
        with self.assertRaises(ValidationError):
            crm.move_opportunity(opportunity, 'lost', self.admin)
        crm.win(opportunity, self.admin)
        self.assertEqual((opportunity.client.name, opportunity.client.email, opportunity.stage), ('Clinique', 'a@example.test', 'won'))


class TrainingTests(ErpTestCase):
    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        cls.program = Program.objects.create(title='Django', slug='django', summary='Web', is_public=True)
        Course.objects.create(program=cls.program, title='Bases', hours=20)
        cls.cohort = TrainingCohort.objects.create(program=cls.program, name='S1', start_date=cls.today + timedelta(days=3),
                                                   end_date=cls.today + timedelta(days=30), capacity=1, status='open')
        CertificateTemplate.objects.create(name='Std', signatory_name='Direction', signatory_title='CGA')

    def enroll(self, name='Jean Pierre Kabila', email='j@example.test'):
        return Enrollment.objects.create(cohort=self.cohort, participant=Participant.objects.create(full_name=name, email=email))

    def certified(self):
        enrollment = self.enroll()
        training.confirm(enrollment, self.admin)
        with self.assertRaises(ValidationError):
            training.issue(enrollment, self.admin)
        exam = Assessment.objects.create(cohort=self.cohort, title='Examen')
        enrollment.attendance_percent = 90
        with self.assertRaises(ValidationError):
            training.decide(enrollment, self.admin)
        AssessmentResult.objects.create(assessment=exam, enrollment=enrollment, score=15)
        training.decide(enrollment, self.admin)
        training.issue(enrollment, self.admin)
        return enrollment.certificate

    def test_certificate_is_earned_verifiable_and_revocable(self):
        certificate = self.certified()
        page = self.client.get(reverse('training:verify_number', args=[certificate.number]))
        self.assertContains(page, 'Certificat authentique')
        self.assertContains(page, 'Jean P. K.')
        for private in ('Kabila', 'j@example.test'):
            self.assertNotContains(page, private)
        self.login(self.admin)
        pdf = self.act('training', 'certificates', certificate, 'pdf')
        self.assertTrue(pdf.content.startswith(b'%PDF'))
        training.revoke(certificate, self.admin, 'fraude')
        page = self.client.get(reverse('training:verify_number', args=[certificate.number]))
        self.assertContains(page, 'Certificat révoqué')
        self.assertNotContains(page, 'fraude')
        self.assertContains(self.client.get(reverse('training:verify_number', args=['CGA-F-2026-AAAAAAAA'])), 'Aucun certificat')

    def test_public_application_does_not_overwrite_or_overbook(self):
        first = self.enroll()
        url = reverse('training:program', args=['django'])
        data = {'cohort': self.cohort.pk, 'full_name': 'Pirate', 'email': 'J@example.test', 'phone': '1'}
        self.assertEqual(self.client.post(url, data).status_code, 302)
        first.participant.refresh_from_db()
        self.assertEqual(first.participant.full_name, 'Jean Pierre Kabila')
        self.assertEqual(self.client.get(reverse('training:list')).status_code, 200)
        training.confirm(first, self.admin)
        with self.assertRaises(ValidationError):
            training.confirm(self.enroll('B', 'b@example.test'), self.admin)


class InternTests(ErpTestCase):
    def test_roll_call_and_visibility(self):
        department = Department.objects.create(name='Dev')
        offer = Internship.objects.create(title='S', category=InternshipCategory.objects.create(name='Pro'), department=department, duration='3 mois',
                                          description='x', responsibilities='x', requirements='x', deadline=self.today)
        make = lambda name, user=None: Intern.objects.create(internship=offer, full_name=name, user=user, start_date=self.in_days(-10), end_date=self.in_days(10))
        person = self.make_user('intern1', 'internship')
        here, away = make('Here', person), make('Away')
        cohort = InternshipCohort.objects.create(name='2026', start_date=self.in_days(-10), end_date=self.in_days(10), status='in_progress')
        for intern in (here, away):
            CohortMember.objects.create(cohort=cohort, intern=intern)
        self.login(self.admin)
        self.assertEqual(self.act('internships', 'cohorts', cohort, 'attendance', date=self.today, absent=[away.pk]).status_code, 302)
        self.assertEqual(InternAttendance.objects.get(intern=away).status, 'absent')
        from apps.interns.services import visible_interns
        self.assertEqual(list(visible_interns(person)), [here])


class DocumentTests(ErpTestCase):
    PDF = b'%PDF-1.4 test'

    def upload(self, document, content=PDF, name='a.pdf'):
        return self.client.post(self.url('documents', 'versions', 'create'), {'document': document.pk, 'file': SimpleUploadedFile(name, content)})

    def test_approval_privacy_and_file_checks(self):
        from tempfile import TemporaryDirectory
        owner, reader = self.make_user('owner', 'direction'), self.staff
        category = DocumentCategory.objects.create(name='RH', requires_approval=True)
        with TemporaryDirectory() as folder, override_settings(MEDIA_ROOT=folder):
            self.login(owner)
            self.assertSaved(self.client.post(self.url('documents', 'documents', 'create'), {'title': 'Règlement', 'category': category.pk, 'visibility': 'company'}))
            document = Document.objects.get()
            self.assertEqual(self.upload(document, b'MZ virus').status_code, 200)
            self.assertFalse(document.versions.exists())
            self.assertSaved(self.upload(document))
            version = document.versions.get()
            self.act('documents', 'documents', document, 'submit')
            self.act('documents', 'documents', document, 'approve', note='')
            document.refresh_from_db()
            self.assertEqual(document.status, 'pending')        # own document
            file_url = self.url('documents', 'versions', 'file', version.pk, 'file')
            self.login(reader)
            self.assertEqual(self.client.get(file_url).status_code, 404)
            self.login(self.admin)
            self.act('documents', 'documents', document, 'approve', note='')
            self.login(reader)
            response = self.client.get(file_url)
            self.assertEqual(b''.join(response.streaming_content), self.PDF)
            self.assertEqual(self.client.get(f'/media/{version.file.name}').status_code, 404)
            self.login(owner)
            self.assertSaved(self.upload(document, self.PDF + b'2'))
            document.refresh_from_db()
            self.assertEqual(document.status, 'draft')          # a new file needs a new approval


class CampaignTests(ErpTestCase):
    def person(self, email, source='manual', status='active'):
        return NewsletterSubscription.objects.create(email=email, source=source, status=status)

    def test_only_consenting_targeted_people_receive(self):
        chosen, by_source = self.person('a@example.test'), self.person('b@example.test', 'quote_request')
        self.person('c@example.test')
        gone, bounced = self.person('d@example.test', 'quote_request', 'unsubscribed'), self.person('e@example.test', 'quote_request')
        Suppression.objects.create(email=bounced.email, reason='bounce')
        audience = Audience.objects.create(name='G', sources=['quote_request'])
        audience.members.set([chosen, gone])
        campaign = Newsletter.objects.create(title='N', subject='S', content_html='x')
        self.assertEqual(campaign.get_active_subscribers().count(), 3)
        mailing.set_target(campaign, self.admin, [audience])
        self.assertEqual(set(campaign.get_active_subscribers()), {chosen, by_source})
        with self.assertRaises(ValidationError):
            mailing.send_now(campaign, self.admin, 99)
        chosen.unsubscribe()
        self.assertEqual(list(ConsentRecord.objects.filter(email=chosen.email).values_list('status', flat=True)), ['unsubscribed', 'active'])
