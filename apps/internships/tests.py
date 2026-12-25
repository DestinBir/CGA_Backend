from datetime import timedelta
from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from apps.website.models import JobApplication

from .forms import InternshipApplicationForm
from .models import Certificate, Department, Intern, Internship, InternshipCategory


class InternshipTestDataMixin:
    def setUp(self):
        self.category, _ = InternshipCategory.objects.get_or_create(
            name='Backend Development',
            defaults={'slug': 'backend-development'},
        )
        self.department, _ = Department.objects.get_or_create(
            name='CODEGA',
            defaults={'slug': 'codega'},
        )
        self.internship = Internship.objects.create(
            title='Django Backend Intern',
            category=self.category,
            department=self.department,
            duration='3 mois',
            location='Bukavu',
            work_mode='hybrid',
            available_positions=2,
            description='Construire des APIs.',
            responsibilities='Développer et tester.',
            requirements='Python, Django.',
            benefits='Mentorat.',
            required_skills='Python, Django, SQL',
            tags='backend, api',
            deadline=timezone.localdate() + timedelta(days=30),
            status='published',
        )


class InternshipModelTests(InternshipTestDataMixin, TestCase):
    def test_internship_slug_and_open_state(self):
        self.assertEqual(self.internship.slug, 'django-backend-intern')
        self.assertTrue(self.internship.is_open)
        self.assertEqual(self.internship.skills_list, ['Python', 'Django', 'SQL'])

    def test_certificate_number_is_generated(self):
        intern = Intern.objects.create(
            internship=self.internship,
            full_name='Jane Candidate',
            start_date=timezone.localdate(),
            end_date=timezone.localdate() + timedelta(days=90),
            status='completed',
        )
        certificate = Certificate.objects.get(intern=intern)
        self.assertTrue(certificate.certificate_number.startswith(f'CGA-INT-{timezone.localdate().year}-'))


class InternshipFormTests(InternshipTestDataMixin, TestCase):
    def test_application_form_requires_consent(self):
        upload = SimpleUploadedFile('resume.pdf', b'%PDF-1.4\n', content_type='application/pdf')
        form = InternshipApplicationForm(
            data={
                'first_name': 'Jane',
                'last_name': 'Candidate',
                'email': 'jane@example.com',
                'country': 'RDC',
                'city': 'Bukavu',
                'university': 'UCB',
                'skills': 'Python',
                'cover_letter': 'Je veux apprendre.',
                'availability': 'Immédiate',
            },
            files={'cv': upload},
        )
        self.assertFalse(form.is_valid())
        self.assertIn('consent', form.errors)


class InternshipViewTests(InternshipTestDataMixin, TestCase):
    def test_public_listing_displays_published_internships(self):
        response = self.client.get(reverse('internships:list'))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, self.internship.title)

    def test_public_intern_profile_without_photo_has_a_visible_avatar(self):
        intern = Intern.objects.create(
            internship=self.internship, full_name='Jane Candidate',
            start_date=timezone.localdate(), end_date=timezone.localdate() + timedelta(days=30),
        )
        response = self.client.get(reverse('internships:intern_profile', args=[intern.slug]))
        self.assertContains(response, '<title>Jane Candidate | Stagiaires CGA</title>', html=True)
        self.assertContains(response, 'aria-hidden="true">JC</span>')
        intern.photo = 'interns/jane.jpg'
        intern.save(update_fields=['photo'])
        response = self.client.get(reverse('internships:intern_profile', args=[intern.slug]))
        self.assertContains(response, 'alt="Jane Candidate"')
        self.assertNotContains(response, 'aria-hidden="true">JC</span>')

    def test_intern_directory_keeps_selected_department(self):
        response = self.client.get(reverse('internships:intern_directory'), {'department': self.department.slug})
        self.assertContains(response, f'<option value="{self.department.slug}" selected>{self.department.name}</option>', html=True)

    def test_public_certificate_verification_displays_validity_without_private_file_access(self):
        intern = Intern.objects.create(
            internship=self.internship,
            full_name='Jane Candidate',
            start_date=timezone.localdate() - timedelta(days=90),
            end_date=timezone.localdate(),
            status='completed',
        )
        certificate = Certificate.objects.get(intern=intern)

        response = self.client.get(
            reverse('internships:certificate_verify_result', kwargs={'uuid': certificate.uuid}),
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Certificat authentique')
        self.assertContains(response, certificate.certificate_number)
        self.assertFalse(response.context['can_view_certificate_file'])

    def test_apply_creates_application(self):
        upload = SimpleUploadedFile('resume.pdf', b'%PDF-1.4\n', content_type='application/pdf')
        response = self.client.post(
            reverse('internships:apply', kwargs={'slug': self.internship.slug}),
            data={
                'first_name': 'Jane',
                'last_name': 'Candidate',
                'email': 'jane@example.com',
                'phone': '+243000',
                'country': 'RDC',
                'city': 'Bukavu',
                'university': 'UCB',
                'faculty': 'Sciences',
                'degree': 'Licence',
                'graduation_year': 2027,
                'skills': 'Python',
                'experience': 'Projets académiques',
                'cover_letter': 'Je veux apprendre.',
                'availability': 'Immédiate',
                'consent': 'on',
            },
            files={'cv': upload},
        )
        self.assertEqual(response.status_code, 302)
        self.assertTrue(JobApplication.objects.filter(
            email='jane@example.com',
            internship=self.internship,
            application_type='internship',
        ).exists())

    def test_dashboard_requires_login(self):
        response = self.client.get(reverse('internships:dashboard_list'))
        self.assertEqual(response.status_code, 302)

    def test_dashboard_allows_staff_role(self):
        User = get_user_model()
        user = User.objects.create_user(username='manager', password='pass12345', role='project_manager')
        self.client.force_login(user)
        response = self.client.get(reverse('internships:dashboard_list'))
        self.assertEqual(response.status_code, 200)

    def test_auto_completed_intern_gets_certificate(self):
        user = get_user_model().objects.create_user(username='manager-complete', role='project_manager')
        self.client.force_login(user)
        intern = Intern.objects.create(
            internship=self.internship, full_name='Finished Intern',
            start_date=timezone.localdate() - timedelta(days=30),
            end_date=timezone.localdate() + timedelta(days=1), status='active',
        )
        Intern.objects.filter(pk=intern.pk).update(end_date=timezone.localdate())
        self.assertFalse(Certificate.objects.filter(intern=intern).exists())
        response = self.client.get(reverse('internships:dashboard_intern_detail', args=[intern.pk]))
        self.assertEqual(response.status_code, 200)
        intern.refresh_from_db()
        self.assertEqual(intern.status, 'completed')
        self.assertTrue(Certificate.objects.filter(intern=intern, status='issued').exists())

    def test_active_intern_cannot_receive_certificate(self):
        user = get_user_model().objects.create_user(username='manager-active', role='project_manager')
        self.client.force_login(user)
        intern = Intern.objects.create(
            internship=self.internship, full_name='Active Intern',
            start_date=timezone.localdate(),
            end_date=timezone.localdate() + timedelta(days=30), status='active',
        )
        response = self.client.post(reverse('internships:dashboard_intern_send_certificate', args=[intern.pk]))
        self.assertEqual(response.status_code, 302)
        self.assertFalse(Certificate.objects.filter(intern=intern).exists())

    def test_revoked_certificate_is_not_sent(self):
        user = get_user_model().objects.create_user(username='manager-revoked', role='project_manager')
        self.client.force_login(user)
        intern = Intern.objects.create(
            internship=self.internship, full_name='Completed Intern',
            start_date=timezone.localdate() - timedelta(days=30),
            end_date=timezone.localdate(), status='completed',
        )
        certificate = Certificate.objects.get(intern=intern)
        certificate.status = 'revoked'
        certificate.save(update_fields=['status'])
        response = self.client.post(reverse('internships:dashboard_intern_send_certificate', args=[intern.pk]))
        self.assertEqual(response.status_code, 302)
        certificate.refresh_from_db()
        self.assertEqual(certificate.status, 'revoked')
        self.assertFalse(certificate.pdf)
