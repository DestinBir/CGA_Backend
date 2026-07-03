from django.contrib.auth import get_user_model
from django.core import mail
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from core.notifications.email import email_backend_can_send, send_due_newsletters
from website.models import Newsletter, NewsletterSubscription


@override_settings(
    EMAIL_BACKEND='django.core.mail.backends.locmem.EmailBackend',
    EMAIL_HOST_PASSWORD='',
)
class ScheduledEmailBackendTests(TestCase):
    def test_due_newsletter_uses_configured_django_backend_without_smtp_credentials(self):
        user = get_user_model().objects.create_user(
            username='editor',
            email='editor@example.com',
            password='pass12345',
            role='marketing',
        )
        NewsletterSubscription.objects.create(
            email='subscriber@example.com',
            name='Subscriber',
            is_active=True,
        )
        newsletter = Newsletter.objects.create(
            title='Newsletter programmée',
            subject='Sujet de test',
            content_html='<p>Bonjour depuis CGA.</p>',
            status='scheduled',
            scheduled_at=timezone.now(),
            created_by=user,
        )

        self.assertTrue(email_backend_can_send())
        processed = send_due_newsletters()

        newsletter.refresh_from_db()
        self.assertEqual(processed[0][0].pk, newsletter.pk)
        self.assertEqual(newsletter.status, 'sent')
        self.assertEqual(newsletter.sent_count, 1)
        self.assertEqual(len(mail.outbox), 1)

    def test_manual_internal_notification_email_uses_configured_backend(self):
        user = get_user_model().objects.create_user(
            username='admin',
            email='admin@example.com',
            password='pass12345',
            role='admin',
        )
        recipient = get_user_model().objects.create_user(
            username='employee',
            email='employee@example.com',
            password='pass12345',
            role='employee',
        )
        self.client.force_login(user)

        response = self.client.post(
            reverse('dashboard:notification_create'),
            data={
                'title': 'Message interne',
                'message': 'Merci de vérifier vos tâches programmées.',
                'notification_type': 'general',
                'users': [recipient.pk],
                'roles': [],
                'link': '/dashboard/',
                'send_email': 'on',
            },
        )

        self.assertEqual(response.status_code, 302)
        self.assertEqual(len(mail.outbox), 1)
        self.assertIn('Message interne', mail.outbox[0].subject)
