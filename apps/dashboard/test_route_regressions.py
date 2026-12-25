import csv
import io
import json
from datetime import date
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from apps.finance.models import Award
from apps.website.models import Feedback, JobApplication, JobListing, LegalPage, NewsletterSubscription, Technology


@patch('apps.dashboard.middleware.AutoMarkOverdueMiddleware._check_overdue_invoices')
class RestoredRouteTests(TestCase):
    def setUp(self):
        self.admin = get_user_model().objects.create_user(username='route-admin', role='admin')
        self.client.force_login(self.admin)
        self.award = Award.objects.create(title='Prize', organization='Organization', award_date=date(2026, 1, 1))
        self.job = JobListing.objects.create(
            title='Engineer', description='Description', job_type='cdi', required_skills='Python',
            location='Remote', contact_email='jobs@example.com', status='draft',
        )
        self.application = JobApplication.objects.create(
            full_name='Applicant', email='candidate@example.com', desired_position='Engineer',
            cover_letter='Motivation', answers={'q1': ['one', 'two']},
        )
        self.subscriber = NewsletterSubscription.objects.create(email='news@example.com', name='=1+1', status='active')
        self.technology = Technology.objects.create(name='Python')
        self.legal = LegalPage.objects.create(title='Custom legal', slug='custom-legal', content='Content')

    def test_nonempty_dashboard_lists_and_detail_pages_render(self, _overdue):
        for name, obj in (
            ('award_list', None), ('award_detail', self.award),
            ('job_listings', None), ('job_listing_detail', self.job),
            ('job_listing_questions', self.job), ('job_listing_delete', self.job),
            ('job_applications', None), ('job_application_detail', self.application),
            ('newsletter_subscribers', None), ('technology_list', None),
            ('technology_detail', self.technology), ('legal_page_list', None),
            ('legal_page_detail', self.legal),
        ):
            with self.subTest(name=name):
                url = reverse('dashboard:' + name, args=[obj.pk] if obj else [])
                self.assertEqual(self.client.get(url).status_code, 200)

    def test_newsletter_filters_export_and_delete(self, _overdue):
        pending = NewsletterSubscription.objects.create(email='pending@example.com', status='pending')
        response = self.client.get(reverse('dashboard:newsletter_subscribers'), {'status': 'pending'})
        self.assertEqual(list(response.context['subscribers']), [pending])
        response = self.client.get(reverse('dashboard:newsletter_subscribers_export'))
        rows = list(csv.reader(io.StringIO(response.content.decode('utf-8'))))
        self.assertIn("'=1+1", [row[1] for row in rows])
        url = reverse('dashboard:newsletter_subscriber_delete', args=[pending.pk])
        self.assertEqual(self.client.get(url).status_code, 405)
        self.assertEqual(self.client.post(url).status_code, 302)
        self.assertFalse(NewsletterSubscription.objects.filter(pk=pending.pk).exists())

    def test_award_create_update_and_delete(self, _overdue):
        data = {'title': 'New', 'organization': 'Org', 'award_date': '2026-03-01'}
        self.assertEqual(self.client.post(reverse('dashboard:award_create'), data).status_code, 302)
        award = Award.objects.get(title='New')
        self.assertEqual(award.created_by, self.admin)
        data['title'] = 'Updated'
        self.assertEqual(self.client.post(reverse('dashboard:award_update', args=[award.pk]), data).status_code, 302)
        award.refresh_from_db()
        self.assertEqual(award.title, 'Updated')
        self.assertEqual(self.client.post(reverse('dashboard:award_delete', args=[award.pk])).status_code, 302)
        self.assertFalse(Award.objects.filter(pk=award.pk).exists())

    def test_career_filters_counts_updates_and_archiving_preserve_data(self, _overdue):
        response = self.client.get(reverse('dashboard:job_listings'), {'status': 'draft'})
        self.assertEqual(response.context['jobs'][0].matching_application_count, 1)
        response = self.client.get(reverse('dashboard:job_applications'), {'position': self.job.pk})
        self.assertEqual(list(response.context['applications']), [self.application])
        detail = reverse('dashboard:job_application_detail', args=[self.application.pk])
        self.assertEqual(self.client.post(detail, {'action': 'update_status', 'status': 'interview'}).status_code, 302)
        self.assertEqual(self.client.post(detail, {'action': 'update_status', 'status': 'invalid'}).status_code, 400)
        self.assertEqual(self.client.post(reverse('dashboard:job_listing_detail', args=[self.job.pk]), {'status': 'published'}).status_code, 302)
        self.job.refresh_from_db()
        self.assertIsNotNone(self.job.published_at)
        self.assertEqual(self.client.post(reverse('dashboard:job_listing_delete', args=[self.job.pk])).status_code, 302)
        self.job.refresh_from_db()
        self.assertEqual(self.job.status, 'archived')
        self.assertEqual(self.client.post(reverse('dashboard:job_application_delete', args=[self.application.pk])).status_code, 302)
        self.application.refresh_from_db()
        self.assertEqual(self.application.status, 'archived')

    def test_career_create_and_question_validation(self, _overdue):
        data = {
            'title': 'Designer', 'description': 'Design', 'job_type': 'cdd', 'experience_level': 'junior',
            'required_skills': 'Design', 'location': 'Bukavu', 'status': 'draft',
            'contact_email': 'jobs@example.com', 'salary_currency': 'USD',
        }
        response = self.client.post(reverse('dashboard:job_listing_create'), data)
        self.assertEqual(response.status_code, 302, response.context['form'].errors if response.context else '')
        self.assertTrue(JobListing.objects.filter(title='Designer').exists())
        url = reverse('dashboard:job_listing_questions', args=[self.job.pk])
        for bad in ('[]', '{"questions": [2]}', '{"questions": [{"id":"x","text":"T","type":"choice"}]}'):
            with self.subTest(bad=bad):
                self.assertEqual(self.client.post(url, {'questions_json': bad}).status_code, 200)
                self.job.refresh_from_db()
                self.assertEqual(self.job.questions, {})
        good = {'questions': [{'id': 'q1', 'text': 'Why?', 'type': 'text', 'required': True}]}
        self.assertEqual(self.client.post(url, {'questions_json': json.dumps(good)}).status_code, 302)
        self.job.refresh_from_db()
        self.assertEqual(self.job.questions, good)

    def test_restricted_routes_reject_unauthorized_users(self, _overdue):
        user = get_user_model().objects.create_user(username='client-role', role='client')
        self.client.force_login(user)
        for name in ('award_list', 'job_listings', 'job_applications', 'newsletter_subscribers', 'newsletter_subscribers_export', 'technology_list', 'legal_page_list'):
            with self.subTest(name=name):
                self.assertIn(self.client.get(reverse('dashboard:' + name)).status_code, (302, 403))


@patch('apps.dashboard.middleware.AutoMarkOverdueMiddleware._check_overdue_invoices')
class PublicFeedbackRouteTests(TestCase):
    def test_empty_and_populated_feedback_pages(self, _overdue):
        self.assertEqual(self.client.get(reverse('website:feedback_list')).status_code, 200)
        self.assertEqual(self.client.get(reverse('website:feedback_create')).status_code, 200)
        approved = Feedback.objects.create(name='Alice', email='alice@example.com', subject='Great', message='Good', rating=5, status='approved')
        pending = Feedback.objects.create(name='Bob', email='bob@example.com', subject='Pending', message='Review', rating=1)
        response = self.client.get(reverse('website:feedback_list'))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context['rating_distribution']['5'], 1)
        self.assertContains(response, 'width: 100%')
        self.assertEqual(self.client.get(reverse('website:feedback_detail', args=[approved.pk])).status_code, 200)
        self.assertEqual(self.client.get(reverse('website:feedback_detail', args=[pending.pk])).status_code, 404)
