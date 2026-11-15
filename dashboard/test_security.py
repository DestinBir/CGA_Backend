from datetime import timedelta

from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from .models import LoginIPState, SecurityEvent


@override_settings(
    SECURITY_LOGIN_FAILURE_LIMIT=3,
    SECURITY_LOGIN_WINDOW_SECONDS=900,
    SECURITY_LOGIN_BLOCK_SECONDS=600,
)
class LoginMonitoringTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(
            username='security-user',
            password='correct-password',
            role='employee',
        )
        self.url = reverse('accounts:login')

    def login_attempt(self, password, ip='192.0.2.10', **extra):
        return self.client.post(
            self.url,
            {'username': self.user.username, 'password': password},
            REMOTE_ADDR=ip,
            **extra,
        )

    def test_failures_block_login_from_same_ip_until_expiry(self):
        for _ in range(3):
            self.assertEqual(self.login_attempt('wrong').status_code, 200)

        response = self.login_attempt('correct-password')
        self.assertEqual(response.status_code, 429)
        self.assertGreater(int(response['Retry-After']), 0)
        self.assertEqual(SecurityEvent.objects.filter(kind=SecurityEvent.Kind.LOGIN_FAILURE).count(), 3)
        self.assertEqual(SecurityEvent.objects.filter(kind=SecurityEvent.Kind.LOGIN_BLOCKED).count(), 1)

        state = LoginIPState.objects.get(ip_address='192.0.2.10')
        state.blocked_until = timezone.now() - timedelta(seconds=1)
        state.save(update_fields=['blocked_until'])
        self.assertEqual(self.login_attempt('correct-password').status_code, 302)
        state.refresh_from_db()
        self.assertEqual(state.failures, 0)
        self.assertIsNone(state.blocked_until)

    def test_untrusted_forwarded_address_does_not_bypass_block(self):
        for number in range(3):
            self.login_attempt('wrong', HTTP_X_FORWARDED_FOR=f'198.51.100.{number + 1}')
        self.assertEqual(self.login_attempt('correct-password', HTTP_X_FORWARDED_FOR='198.51.100.99').status_code, 429)
        self.assertEqual(self.login_attempt('correct-password', ip='192.0.2.11').status_code, 302)

    def test_success_resets_failures_and_records_no_credentials(self):
        self.login_attempt('wrong')
        self.assertEqual(self.login_attempt('correct-password').status_code, 302)
        self.assertEqual(LoginIPState.objects.get(ip_address='192.0.2.10').failures, 0)
        self.assertTrue(SecurityEvent.objects.filter(kind=SecurityEvent.Kind.LOGIN_SUCCESS, user=self.user).exists())
        self.assertEqual(SecurityEvent.objects.filter(kind=SecurityEvent.Kind.LOGIN_FAILURE, user__isnull=True).count(), 1)

    def test_expired_block_starts_a_new_failure_window(self):
        for _ in range(3):
            self.login_attempt('wrong')
        state = LoginIPState.objects.get(ip_address='192.0.2.10')
        state.blocked_until = timezone.now() - timedelta(seconds=1)
        state.save(update_fields=['blocked_until'])

        self.assertEqual(self.login_attempt('wrong').status_code, 200)
        state.refresh_from_db()
        self.assertEqual(state.failures, 1)
        self.assertIsNone(state.blocked_until)
        self.assertEqual(self.login_attempt('correct-password').status_code, 302)

    def test_missing_ip_rejects_login(self):
        response = self.login_attempt('correct-password', ip='')
        self.assertEqual(response.status_code, 503)

    def test_access_denial_is_recorded(self):
        self.client.force_login(self.user)
        response = self.client.get(reverse('dashboard:security_monitoring'), REMOTE_ADDR='192.0.2.10')
        self.assertEqual(response.status_code, 403)
        self.assertTrue(SecurityEvent.objects.filter(
            kind=SecurityEvent.Kind.ACCESS_DENIED,
            user=self.user,
            ip_address='192.0.2.10',
        ).exists())

    def test_monitoring_is_restricted_to_admin_and_filtered(self):
        url = reverse('dashboard:security_monitoring')
        self.assertEqual(self.client.get(url).status_code, 302)
        admin = get_user_model().objects.create_user(username='security-admin', password='pass', role='admin')
        self.client.force_login(admin)
        SecurityEvent.objects.create(kind=SecurityEvent.Kind.LOGIN_FAILURE, ip_address='192.0.2.40')
        SecurityEvent.objects.create(kind=SecurityEvent.Kind.LOGIN_BLOCKED, ip_address='192.0.2.41')
        response = self.client.get(url, {'kind': SecurityEvent.Kind.LOGIN_FAILURE})
        self.assertEqual(response.status_code, 200)
        self.assertIn('no-store', response['Cache-Control'])
        self.assertContains(response, '192.0.2.40')
        self.assertNotContains(response, '192.0.2.41')
