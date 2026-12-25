from datetime import timedelta
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from apps.dashboard.models import Notification
from apps.internships.models import Certificate, Intern, Mentor
from apps.internships.tests import InternshipTestDataMixin


@patch('apps.dashboard.middleware.AutoMarkOverdueMiddleware._check_overdue_invoices')
class InternshipInternalLinkTests(InternshipTestDataMixin, TestCase):
    def setUp(self):
        super().setUp()
        users = get_user_model().objects
        self.owner = users.create_user(username='owner', role='internship')
        self.other = users.create_user(username='other', role='internship')
        self.staff = users.create_user(username='staff', role='admin')
        self.mentor_user = users.create_user(username='mentor', role='employee')
        self.mentor = Mentor.objects.create(user=self.mentor_user, department=self.department)
        self.intern = Intern.objects.create(
            user=self.owner, mentor=self.mentor, internship=self.internship, full_name='Stagiaire Exemple',
            start_date=timezone.localdate(), end_date=timezone.localdate() + timedelta(days=30),
        )
        self.certificate = Certificate.objects.create(intern=self.intern)
        self.url = reverse('internships:dashboard_certificate_detail', args=[self.certificate.uuid])
        self.public_url = reverse('internships:certificate_verify_result', args=[self.certificate.uuid])

    def test_owner_links_to_certificate_inside_dashboard(self, _overdue):
        self.client.force_login(self.owner)
        response = self.client.get(reverse('internships:applicant_dashboard'))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, f'href="{self.url}"', count=2)
        self.assertNotContains(response, f'href="{self.public_url}"')
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'dashboard_base.html')
        self.assertContains(response, self.certificate.certificate_number)
        self.assertContains(response, reverse('internships:certificate_download', args=[self.certificate.pk]))
        self.assertContains(response, f'href="{self.public_url}"')
        self.assertEqual(response.context['back_url'], reverse('internships:applicant_dashboard'))

    def test_staff_and_assigned_mentor_use_internal_detail(self, _overdue):
        for user in (self.staff, self.mentor_user):
            with self.subTest(user=user.username):
                self.client.force_login(user)
                response = self.client.get(reverse('internships:dashboard_intern_detail', args=[self.intern.pk]))
                self.assertEqual(response.status_code, 200)
                self.assertContains(response, f'href="{self.url}"')
                response = self.client.get(self.url)
                self.assertEqual(response.status_code, 200)
                self.assertEqual(response.context['back_url'], reverse('internships:dashboard_intern_detail', args=[self.intern.pk]))

    def test_access_control_and_public_verification_remain_separate(self, _overdue):
        self.assertEqual(self.client.get(self.url).status_code, 302)
        self.assertEqual(self.client.get(self.public_url).status_code, 200)
        self.client.force_login(self.other)
        self.assertEqual(self.client.get(self.url).status_code, 404)
        self.assertEqual(self.client.get(self.public_url).status_code, 200)

    def test_revoked_certificate_has_no_download(self, _overdue):
        self.certificate.status = 'revoked'
        self.certificate.save(update_fields=['status'])
        self.client.force_login(self.owner)
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, self.certificate.get_status_display())
        self.assertNotContains(response, reverse('internships:certificate_download', args=[self.certificate.pk]))
        self.assertNotContains(response, reverse('internships:certificate_preview', args=[self.certificate.pk]))

    def test_new_and_existing_staff_notifications_use_internal_link(self, _overdue):
        generated = Notification.objects.get(user=self.staff, title='Certificat généré')
        self.assertEqual(generated.link, self.url)
        old = Notification.objects.create(user=self.staff, title='Certificat généré', message='Ancien',
                                          notification_type='general', link=self.public_url)
        self.client.force_login(self.staff)
        response = self.client.get(reverse('dashboard:notifications'))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, f'href="{self.url}"', count=2)
        old.refresh_from_db()
        self.assertEqual(old.link, self.public_url)

    def test_other_notification_links_are_unchanged(self, _overdue):
        other = Notification(user=self.staff, title='Lien de vérification', link=self.public_url)
        self.assertEqual(other.dashboard_link, self.public_url)
        other.title = 'Certificat généré'
        other.link = '/certificate/verify/invalid/'
        self.assertEqual(other.dashboard_link, other.link)
