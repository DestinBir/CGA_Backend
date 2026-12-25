from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core import mail
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from apps.core.notifications.email import send_newsletter_to_subscribers
from apps.website.models import Newsletter, NewsletterSubscription


@override_settings(
    EMAIL_BACKEND='django.core.mail.backends.locmem.EmailBackend',
    SITE_URL='https://example.com',
)
class NewsletterWorkflowTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(username='editor', role='marketing', password='password')
        self.newsletter = Newsletter.objects.create(title='News', subject='Hello', content_html='<p>News</p>')

    def test_public_subscription_sends_confirmation_link(self):
        response = self.client.post(reverse('website:newsletter'), {'email': 'new@example.com', 'name': 'Alice'})
        self.assertEqual(response.status_code, 302)
        sub = NewsletterSubscription.objects.get(email='new@example.com')
        self.assertEqual(sub.status, 'pending')
        confirmation = next(email for email in mail.outbox if email.to == [sub.email])
        self.assertIn(sub.get_confirm_url(), confirmation.alternatives[0].content)
        self.client.get(sub.get_confirm_url())
        sub.refresh_from_db()
        self.assertEqual(sub.status, 'active')

    def test_background_sync_preserves_subscription_and_opt_out(self):
        active = NewsletterSubscription.subscribe('active@example.com', auto_confirm=True)
        opted_out = NewsletterSubscription.subscribe('optout@example.com', auto_confirm=True)
        opted_out.unsubscribe()
        NewsletterSubscription.subscribe(active.email, source='client_record')
        NewsletterSubscription.subscribe(opted_out.email, source='client_record')
        active.refresh_from_db()
        opted_out.refresh_from_db()
        self.assertEqual(active.status, 'active')
        self.assertEqual(opted_out.status, 'unsubscribed')

    def test_explicit_resubscription_requires_confirmation(self):
        sub = NewsletterSubscription.subscribe('optout@example.com', auto_confirm=True)
        sub.unsubscribe()
        self.client.post(reverse('website:newsletter'), {'email': sub.email, 'name': 'Alice'})
        sub.refresh_from_db()
        self.assertEqual(sub.status, 'pending')
        self.assertIsNone(sub.confirmed_at)

    def test_campaign_has_personal_unsubscribe_url_and_log(self):
        sub = NewsletterSubscription.subscribe('active@example.com', auto_confirm=True)
        send_newsletter_to_subscribers(self.newsletter)
        self.assertEqual(mail.outbox[0].to, [sub.email])
        self.assertIn('https://example.com' + sub.get_unsubscribe_url(), mail.outbox[0].alternatives[0].content)
        self.assertEqual(self.newsletter.logs.get(status='success').subscriber, sub)
        self.client.post(sub.get_unsubscribe_url())
        sub.refresh_from_db()
        self.assertEqual(sub.status, 'unsubscribed')

    def test_scheduled_newsletter_can_be_edited_and_deleted(self):
        self.client.force_login(self.user)
        self.newsletter.status = 'scheduled'
        self.newsletter.scheduled_at = timezone.now()
        self.newsletter.save()
        self.assertEqual(self.client.get(reverse('dashboard:newsletter_edit', args=[self.newsletter.pk])).status_code, 200)
        self.assertEqual(self.client.post(reverse('dashboard:newsletter_delete', args=[self.newsletter.pk])).status_code, 302)
        self.assertFalse(Newsletter.objects.filter(pk=self.newsletter.pk).exists())

    def test_partial_failure_is_not_reported_as_success(self):
        NewsletterSubscription.subscribe('one@example.com', auto_confirm=True)
        self.client.force_login(self.user)
        with patch('apps.core.notifications.email.EmailMultiAlternatives.send', side_effect=RuntimeError('delivery failed')):
            response = self.client.post(reverse('dashboard:newsletter_send', args=[self.newsletter.pk]), follow=True)
        self.newsletter.refresh_from_db()
        self.assertEqual(self.newsletter.status, 'failed')
        self.assertNotContains(response, 'Newsletter envoyée avec succès')

    def test_partial_send_retry_preserves_success_and_sends_only_failed_recipient(self):
        NewsletterSubscription.subscribe('first@example.com', auto_confirm=True)
        NewsletterSubscription.subscribe('second@example.com', auto_confirm=True)
        with patch('apps.core.notifications.email.EmailMultiAlternatives.send', side_effect=[1, RuntimeError('failed')]):
            send_newsletter_to_subscribers(self.newsletter)
        self.assertEqual(self.newsletter.status, 'failed')
        success = self.newsletter.logs.get(status='success').email
        failed = self.newsletter.logs.get(status='failed').email
        send_newsletter_to_subscribers(self.newsletter)
        self.assertEqual(self.newsletter.status, 'sent')
        self.assertEqual(self.newsletter.sent_count, 2)
        self.assertEqual([email.to for email in mail.outbox], [[failed]])
        self.assertEqual(self.newsletter.logs.filter(email=success, status='success').count(), 1)

    def test_retry_does_not_resend_to_successful_recipients(self):
        first = NewsletterSubscription.subscribe('first@example.com', auto_confirm=True)
        second = NewsletterSubscription.subscribe('second@example.com', auto_confirm=True)
        self.newsletter.status = 'failed'
        self.newsletter.save()
        self.newsletter.logs.create(subscriber=first, email=first.email, status='success')
        send_newsletter_to_subscribers(self.newsletter)
        self.assertEqual([email.to for email in mail.outbox], [[second.email]])
        self.assertTrue(self.newsletter.logs.filter(email=first.email, status='success').exists())

    def test_partial_campaign_cannot_be_edited_before_retry(self):
        sub = NewsletterSubscription.subscribe('first@example.com', auto_confirm=True)
        self.newsletter.status = 'failed'
        self.newsletter.save()
        self.newsletter.logs.create(subscriber=sub, email=sub.email, status='success')
        self.client.force_login(self.user)
        self.assertEqual(self.client.get(reverse('dashboard:newsletter_edit', args=[self.newsletter.pk])).status_code, 404)

    @override_settings(EMAIL_BACKEND='django.core.mail.backends.console.EmailBackend')
    def test_console_backend_does_not_report_campaign_as_sent(self):
        NewsletterSubscription.subscribe('active@example.com', auto_confirm=True)
        with self.assertRaises(ValueError):
            send_newsletter_to_subscribers(self.newsletter)
        self.newsletter.refresh_from_db()
        self.assertEqual(self.newsletter.status, 'draft')

    def test_stale_send_request_does_not_resend(self):
        NewsletterSubscription.subscribe('active@example.com', auto_confirm=True)
        stale = Newsletter.objects.get(pk=self.newsletter.pk)
        send_newsletter_to_subscribers(self.newsletter)
        with self.assertRaises(ValueError):
            send_newsletter_to_subscribers(stale)
        self.assertEqual(len(mail.outbox), 1)
