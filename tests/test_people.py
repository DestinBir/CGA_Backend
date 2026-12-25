from datetime import timedelta
from decimal import Decimal

from django.core import mail
from django.core.exceptions import ValidationError
from django.urls import reverse
from django.utils import timezone

from apps.hr import services as hr
from apps.hr.models import Employee, EmploymentContract, LeaveRequest, LeaveType, SalaryRecord
from apps.organization.models import Announcement, DepartmentDetail, JobPosition
from apps.recruitment import services as recruitment
from apps.recruitment.models import Candidacy, Interview, JobOffer, Stage
from apps.internships.models import Department
from apps.website.models import JobApplication

from .base import ErpTestCase


class PeopleCase(ErpTestCase):
    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        cls.hr = cls.make_user('hr', 'employee')
        from apps.access.models import Role, UserRole
        UserRole.objects.create(user=cls.hr, role=Role.objects.get(slug='hr_manager'))
        cls.department = Department.objects.create(name='Ingénierie')
        cls.position = JobPosition.objects.create(title='Développeur', department=cls.department)
        cls.boss_user, cls.other_user = cls.make_user('boss'), cls.make_user('other')
        common = {'department': cls.department, 'position': cls.position, 'hired_on': cls.today - timedelta(days=400)}
        cls.boss = Employee.objects.create(first_name='Bea', last_name='Boss', user=cls.boss_user, **common)
        cls.employee = Employee.objects.create(first_name='Eli', last_name='Employe', user=cls.staff, manager=cls.boss,
                                               national_id='SECRET-ID', **common)
        cls.other = Employee.objects.create(first_name='Oli', last_name='Autre', user=cls.other_user, **common)
        cls.annual = LeaveType.objects.create(name='Annuel', annual_days=10)

    def monday(self, weeks=2):
        return self.today + timedelta(days=7 * weeks - self.today.weekday())


class HrTests(PeopleCase):
    def test_directory_is_scoped_to_self_and_reports(self):
        def names(user):
            self.login(user)
            response = self.client.get(self.url('hr', 'leave-requests'))
            self.assertEqual(response.status_code, 200)
            return {row['object'].employee for row in response.context['rows']}
        for employee in (self.employee, self.other):
            LeaveRequest.objects.create(employee=employee, leave_type=self.annual, start_date=self.monday(),
                                        end_date=self.monday())
        self.assertEqual(names(self.staff), {self.employee})
        self.assertEqual(names(self.boss_user), {self.employee})
        self.assertEqual(names(self.hr), {self.employee, self.other})

    def test_personal_data_needs_its_own_permission(self):
        from apps.access.models import Effect, Permission
        from apps.access.services import set_override
        url = self.url('hr', 'employees', 'detail', self.employee.pk)
        self.login(self.hr)
        self.assertContains(self.client.get(url), 'SECRET-ID')
        set_override(self.hr, Permission.objects.get(codename='hr.view_personal_data'), Effect.DENY, self.admin)
        self.assertNotContains(self.client.get(url), 'SECRET-ID')
        self.assertNotIn('national_id', self.client.get(
            self.url('hr', 'employees', 'update', self.employee.pk)).context['form'].fields)

    def test_leave_workflow_and_balance(self):
        self.login(self.staff)
        start = self.monday()
        data = {'employee': self.employee.pk, 'leave_type': self.annual.pk, 'start_date': start,
                'end_date': start + timedelta(days=6), 'reason': 'Repos'}
        self.assertSaved(self.client.post(self.url('hr', 'leave-requests', 'create'), data))
        leave = LeaveRequest.objects.get()
        self.assertEqual(leave.days, 5)
        self.assertEqual(self.client.post(self.url('hr', 'leave-requests', 'create'), data).status_code, 200)
        self.assertEqual(self.act('hr', 'leave-requests', leave, 'approve').status_code, 403)
        self.login(self.hr)
        self.assertEqual(self.act('hr', 'leave-requests', leave, 'approve').status_code, 302)
        leave.refresh_from_db()
        self.assertEqual((leave.status, leave.reviewed_by), ('approved', self.hr))
        self.assertEqual(self.employee.attendances.filter(status='leave').count(), 5)
        self.assertEqual(hr.leave_balance(self.employee, self.annual, start.year), 5)
        too_long = LeaveRequest.objects.create(employee=self.employee, leave_type=self.annual,
                                               start_date=start + timedelta(days=7), end_date=start + timedelta(days=18))
        if too_long.start_date.year == start.year:
            with self.assertRaises(ValidationError):
                hr.approve_leave(too_long, self.hr)

    def test_cannot_request_for_someone_else(self):
        self.login(self.staff)
        response = self.client.post(self.url('hr', 'leave-requests', 'create'), {
            'employee': self.other.pk, 'leave_type': self.annual.pk, 'start_date': self.monday(),
            'end_date': self.monday()})
        self.assertIn('employee', response.context['form'].errors)
        self.assertFalse(LeaveRequest.objects.exists())

    def test_contract_activation_sets_salary_and_closes_previous(self):
        def contract(start, salary):
            return EmploymentContract.objects.create(employee=self.employee, start_date=start, salary=salary)
        old, new = contract(self.in_days(-300), 500), contract(self.in_days(-10), 700)
        hr.activate_contract(old, self.hr)
        hr.activate_contract(new, self.hr)
        old.refresh_from_db()
        self.assertEqual((old.status, old.end_date), ('ended', self.in_days(-11)))
        self.assertEqual(SalaryRecord.current(self.employee).amount, Decimal('700'))
        self.assertEqual(SalaryRecord.current(self.employee, self.in_days(-200)).amount, Decimal('500'))
        self.login(self.hr)
        self.assertRedirects(self.client.get(self.url('hr', 'contracts', 'update', new.pk)),
                             self.url('hr', 'contracts', 'detail', new.pk))

    def test_termination_suspends_the_account(self):
        hr.terminate(self.employee, self.hr, self.today, 'Démission')
        self.staff.refresh_from_db()
        self.assertFalse(self.staff.is_active)
        self.assertEqual(self.employee.history.first().event, 'Sortie')

    def test_hierarchy_loops_are_refused(self):
        self.boss.manager = self.employee
        with self.assertRaises(ValidationError):
            self.boss.full_clean()
        child = Department.objects.create(name='Qualité')
        DepartmentDetail.objects.create(department=child, parent=self.department)
        with self.assertRaises(ValidationError):
            DepartmentDetail(department=self.department, parent=child).full_clean()

    def test_announcement_reaches_only_its_department(self):
        from apps.dashboard.models import Notification
        secret = Announcement.objects.create(title='Interne', body='x', department=Department.objects.create(name='RH'))
        everyone = Announcement.objects.create(title='Tous', body='x')
        self.login(self.admin)
        for item in (secret, everyone):
            self.assertEqual(self.act('organization', 'announcements', item, 'publish').status_code, 302)
        self.login(self.staff)
        response = self.client.get(self.url('organization', 'announcements'))
        self.assertContains(response, 'Tous')
        self.assertEqual(self.client.get(self.url('organization', 'announcements', 'detail', secret.pk)).status_code, 404)
        self.assertFalse(Notification.objects.filter(user=self.staff, title='Interne').exists())

    def test_pages_render(self):
        self.login(self.admin)
        self.assertContains(self.client.get(reverse('organization:chart')), 'Ingénierie')
        self.assertEqual(self.client.get(self.url('hr', 'leave-requests', 'calendar')).status_code, 200)


class RecruitmentTests(PeopleCase):
    def candidate(self, stage=None):
        application = JobApplication.objects.create(full_name='Aline Kasi', email='aline@example.test',
                                                    desired_position='Développeur', cover_letter='Motivée')
        candidacy = application.candidacy
        if stage:
            Candidacy.objects.filter(pk=candidacy.pk).update(stage=stage)
            candidacy.refresh_from_db()
        return candidacy

    def offer(self, candidacy, **extra):
        return JobOffer.objects.create(**{'candidacy': candidacy, 'position': self.position, 'salary': 900,
                                          'start_date': self.in_days(30), 'expires_on': self.in_days(10),
                                          'created_by': self.hr, **extra})

    def test_public_application_creates_a_candidacy(self):
        candidacy = self.candidate()
        self.assertEqual(candidacy.stage, Stage.SUBMITTED)
        candidacy.application.status = 'screening'
        candidacy.application.save()
        candidacy.refresh_from_db()
        self.assertEqual(candidacy.stage, Stage.REVIEW)

    def test_full_path_to_employee(self):
        candidacy = self.candidate()
        self.login(self.hr)
        when = timezone.localtime() + timedelta(days=2)
        self.assertSaved(self.client.post(self.url('recruitment', 'interviews', 'create'), {
            'candidacy': candidacy.pk, 'scheduled_at': when.strftime('%Y-%m-%dT%H:%M'), 'duration_minutes': 45,
            'mode': 'onsite', 'interviewers': [self.boss_user.pk]}))
        candidacy.refresh_from_db()
        self.assertEqual(candidacy.stage, Stage.INTERVIEW_SCHEDULED)
        recruitment.complete_interview(Interview.objects.get(), self.hr)
        self.assertEqual(self.act('recruitment', 'candidates', candidacy, 'select').status_code, 302)
        candidacy.refresh_from_db()
        offer = self.offer(candidacy)
        self.act('recruitment', 'offers', offer, 'submit')
        self.assertEqual(self.act('recruitment', 'offers', offer, 'approve').status_code, 403)
        self.login(self.admin)
        self.act('recruitment', 'offers', offer, 'approve')
        self.login(self.hr)
        with self.captureOnCommitCallbacks(execute=True):
            self.act('recruitment', 'offers', offer, 'send')
        offer.refresh_from_db()
        self.assertEqual(offer.status, 'sent')
        self.assertTrue(any(str(offer.token) in m.alternatives[0][0] for m in mail.outbox if m.alternatives))
        self.client.logout()
        url = reverse('recruitment:offer', args=[offer.token])
        self.assertContains(self.client.get(url), 'Développeur')
        self.client.post(url, {'answer': 'accept'})
        self.client.post(url, {'answer': 'decline'})
        offer.refresh_from_db()
        self.assertEqual(offer.status, 'accepted')
        self.login(self.hr)
        self.act('recruitment', 'offers', offer, 'hire')
        candidacy.refresh_from_db()
        self.assertEqual(candidacy.employee.contracts.get().salary, Decimal('900'))

    def test_board_refuses_shortcuts(self):
        candidacy = self.candidate()
        self.login(self.hr)
        move = self.url('recruitment', 'candidates', 'move', candidacy.pk)
        self.assertEqual(self.client.post(move, {'value': 'accepted'}).status_code, 409)
        self.assertEqual(self.client.post(move, {'value': 'review'}).status_code, 204)
        self.assertEqual(self.client.get(self.url('recruitment', 'candidates', 'board')).status_code, 200)
        self.login(self.staff)
        self.assertEqual(self.client.post(move, {'value': 'shortlisted'}).status_code, 403)

    def test_internal_notes_never_reach_the_candidate(self):
        candidacy = self.candidate()
        candidacy.application.notes = 'NOTE-INTERNE'
        candidacy.application.save()
        mail.outbox.clear()
        recruitment.reject(candidacy, self.hr, 'MOTIF-INTERNE', 'Merci pour votre intérêt')
        body = ''.join(m.alternatives[0][0] if m.alternatives else m.body for m in mail.outbox)
        self.assertIn('Merci pour votre intérêt', body)
        self.assertNotIn('INTERNE', body)

    def test_draft_and_expired_offers_are_closed(self):
        offer = self.offer(self.candidate(Stage.SELECTED))
        url = reverse('recruitment:offer', args=[offer.token])
        self.assertEqual(self.client.get(url).status_code, 404)
        JobOffer.objects.filter(pk=offer.pk).update(status='sent', expires_on=self.in_days(-1))
        self.client.post(url, {'answer': 'accept'})
        offer.refresh_from_db()
        self.assertEqual(offer.status, 'sent')
