from django.contrib.auth import get_user_model
from django.core import mail
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone
from unittest.mock import patch

from apps.core.notifications.email import email_backend_can_send, send_due_newsletters
from apps.dashboard.models import Notification
from apps.website.models import Newsletter, NewsletterSubscription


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
        NewsletterSubscription.subscribe(
            email='subscriber@example.com',
            name='Subscriber',
            auto_confirm=True,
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
        self.assertEqual(mail.outbox[0].to, [recipient.email])
        self.assertIn('Merci de vérifier', mail.outbox[0].body)
        self.assertEqual(Notification.objects.filter(user=recipient, title='Message interne').count(), 1)

    def test_notification_recipients_are_deduplicated_and_role_restricted(self):
        admin = get_user_model().objects.create_user(username='director', role='direction')
        employee = get_user_model().objects.create_user(
            username='person', email='person@example.com', role='employee'
        )
        self.client.force_login(admin)
        data = {
            'title': 'Message', 'message': 'Bonjour', 'notification_type': 'general',
            'users': [employee.pk], 'roles': ['employee'], 'send_email': 'on',
        }
        with patch('apps.dashboard.middleware.AutoMarkOverdueMiddleware._check_overdue_invoices'):
            response = self.client.post(reverse('dashboard:notification_create'), data)
        self.assertEqual(response.status_code, 302)
        self.assertEqual(Notification.objects.filter(user=employee, title='Message').count(), 1)
        self.assertEqual(sum(email.to == [employee.email] for email in mail.outbox), 1)
        notification_count = Notification.objects.filter(title='Message').count()
        email_count = len(mail.outbox)
        self.client.force_login(employee)
        with patch('apps.dashboard.middleware.AutoMarkOverdueMiddleware._check_overdue_invoices'):
            response = self.client.post(reverse('dashboard:notification_create'), data)
        self.assertRedirects(response, reverse('dashboard:home'), fetch_redirect_response=False)
        self.assertEqual(Notification.objects.filter(title='Message').count(), notification_count)
        self.assertEqual(len(mail.outbox), email_count)

    @override_settings(EMAIL_BACKEND='django.core.mail.backends.console.EmailBackend')
    def test_console_backend_does_not_claim_to_deliver(self):
        self.assertFalse(email_backend_can_send())

    @override_settings(EMAIL_BACKEND='django.core.mail.backends.smtp.EmailBackend')
    @patch('apps.core.notifications.email.get_email_runtime_config')
    def test_smtp_requires_credentials(self, config):
        config.return_value = {'host': 'mail.example.com', 'username': 'sender', 'password': ''}
        self.assertFalse(email_backend_can_send())
        config.return_value['password'] = 'configured'
        self.assertTrue(email_backend_can_send())

    def test_notification_without_recipients_displays_form_error(self):
        admin = get_user_model().objects.create_user(username='admin-empty', role='admin')
        self.client.force_login(admin)
        with patch('apps.dashboard.middleware.AutoMarkOverdueMiddleware._check_overdue_invoices'):
            response = self.client.post(reverse('dashboard:notification_create'), {
                'title': 'Message', 'message': 'Bonjour', 'notification_type': 'general',
            })
        self.assertContains(response, 'Sélectionnez au moins un rôle ou un utilisateur destinataire.')
