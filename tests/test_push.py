"""Push notifications: encryption, who is alerted, and when a device is forgotten."""

import json
import os
import tempfile
from io import StringIO
from pathlib import Path
from unittest.mock import patch

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives.asymmetric.utils import encode_dss_signature
from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import SimpleTestCase, override_settings
from django.urls import reverse
from urllib3.exceptions import NewConnectionError

from apps.access.services import end_sessions
from apps.dashboard.models import Conversation, Notification
from apps.integrations import http
from apps.notifications import webpush
from apps.notifications.models import Category, NotificationPreference, PushDevice
from apps.notifications.services import notify

from .base import ErpTestCase

KEY = webpush.new_private_key()
# RFC 8291, section 5
RECEIVER = 'BCVxsr7N_eNgVRqvHtD0zTZsEc6-VV-JvLexhqUzORcxaOzi6-AYWXvTBHm4bjyPjs7Vd8pZGH6SRpkNtoIAiw4'
AUTH = 'BTBZMqHH6r4Tts7J_aSIgg'
ADDRESS = 'https://fcm.googleapis.com/fcm/send/'


class WebPushTests(SimpleTestCase):
    def test_encryption_matches_the_example_of_the_standard(self):
        body = webpush.encrypt(
            b'When I grow up, I want to be a watermelon',
            RECEIVER,
            AUTH,
            sender=webpush._private('yfWPiYE-n46HLnH0KqZOF1fJJU3MYrct3AELtAQ-oRw'),
            salt=webpush.decode('DGv6ra1nlYgDCS1FRnbzlw'),
        )
        self.assertEqual(
            webpush.encode(body),
            (
                'DGv6ra1nlYgDCS1FRnbzlwAAEABBBP4z9KsN6nGRTbVYI_c7VJSPQTBtkgcy27ml'
                'mlMoZIIgDll6e3vCYLocInmYWAmS6TlzAC8wEqKK6PBru3jl7A_yl95bQpu6cVPT'
                'pK4Mqgkf1CXztLVBSt2Ks3oZwbuwXPXLWyouBWLVWGNWQexSgSxsj_Qulcy4a-fN'
            ),
        )

    @override_settings(WEBPUSH_PRIVATE_KEY=KEY, WEBPUSH_CONTACT='https://cga.test')
    def test_the_sender_signs_for_one_push_service(self):
        token, public = webpush.authorization(ADDRESS + 'x').removeprefix('vapid t=').split(', k=')
        head, claims, signature = token.split('.')
        claims, raw = json.loads(webpush.decode(claims)), webpush.decode(signature)
        self.assertEqual((claims['aud'], claims['sub']), ('https://fcm.googleapis.com', 'https://cga.test'))
        self.assertEqual(public, webpush.public_key())
        verifier = ec.EllipticCurvePublicKey.from_encoded_point(ec.SECP256R1(), webpush.decode(public))
        signed = encode_dss_signature(int.from_bytes(raw[:32], 'big'), int.from_bytes(raw[32:], 'big'))
        verifier.verify(
            signed,
            f'{head}.{webpush.encode(json.dumps(claims, separators=(",", ":")).encode())}'.encode(),
            ec.ECDSA(hashes.SHA256()),
        )
        with self.assertRaises(InvalidSignature):
            verifier.verify(signed, b'other', ec.ECDSA(hashes.SHA256()))

    def test_only_the_browsers_push_services_are_called(self):
        for url in (
            ADDRESS + 'a',
            'https://updates.push.services.mozilla.com/wpush/v2/a',
            'https://web.push.apple.com/a',
            'https://wns2-par02p.notify.windows.com/w/?token=a',
        ):
            self.assertTrue(webpush.valid_endpoint(url), url)
        for url in (
            'http://fcm.googleapis.com/a',
            'https://fcm.googleapis.com.evil.test/a',
            'https://evilpush.apple.com/a',
            'https://127.0.0.1/a',
            'https://user@fcm.googleapis.com/a',
            'https://fcm.googleapis.com:8443/a',
            'https://fcm.googleapis.com/a\r\nX: y',
            'https://fcm.googleapis.com:x/a',
            '',
            ADDRESS + 'a' * 2000,
        ):
            self.assertFalse(webpush.valid_endpoint(url), url)
        self.assertTrue(webpush.valid_keys(RECEIVER, AUTH))
        self.assertFalse(webpush.valid_keys(RECEIVER[:-4] + 'AAAA', AUTH))
        self.assertFalse(webpush.valid_keys(RECEIVER, 'AAAA'))
        self.assertFalse(webpush.valid_keys('é', AUTH))

    def test_the_key_command_never_replaces_a_key(self):
        with tempfile.TemporaryDirectory() as folder, override_settings(BASE_DIR=Path(folder), WEBPUSH_PRIVATE_KEY=''):
            path = Path(folder) / '.env'
            path.write_text('A=1')
            out = StringIO()
            call_command('push_keys', '--write', stdout=out)
            lines = path.read_text().splitlines()
            self.assertEqual(lines[0], 'A=1')
            key = lines[1].removeprefix('WEBPUSH_PRIVATE_KEY=')
            self.assertEqual(len(webpush.decode(key)), 32)
            self.assertNotIn(key, out.getvalue())
            with self.assertRaises(CommandError):
                call_command('push_keys', '--write', stdout=out)
            os.remove(path)
            call_command('push_keys', '--write', stdout=out)
            self.assertEqual(path.stat().st_mode & 0o777, 0o600)


class OutgoingCallTests(SimpleTestCase):
    """The client shared by webhooks, monitoring and push."""

    def call(self, *addresses, fails=()):
        found = [(None, None, None, '', (a, 443)) for a in addresses]
        tried = []

        def connect(method, address, *args):
            tried.append(address)
            if address in fails:
                raise NewConnectionError(None, 'unreachable')
            return 200, b''

        with (
            patch('apps.integrations.http.socket.getaddrinfo', return_value=found),
            patch('apps.integrations.http._call', side_effect=connect),
        ):
            try:
                return http.request('POST', 'https://push.example.com/')[0], tried
            except (NewConnectionError, http.UnsafeAddress) as error:
                return type(error).__name__, tried

    def test_ipv4_comes_first_and_the_next_address_is_tried(self):
        self.assertEqual(self.call('2001:4860:4802::1', '216.239.38.57'), (200, ['216.239.38.57']))
        self.assertEqual(
            self.call('216.239.36.55', '216.239.38.57', fails=['216.239.36.55']),
            (200, ['216.239.36.55', '216.239.38.57']),
        )
        self.assertEqual(self.call('216.239.36.55', fails=['216.239.36.55'])[0], 'NewConnectionError')

    def test_one_internal_address_refuses_them_all(self):
        self.assertEqual(self.call('216.239.36.55', '10.0.0.1'), ('UnsafeAddress', []))
        self.assertEqual(self.call('216.239.36.55', '216.239.36.56', '216.239.36.57', '::1'), ('UnsafeAddress', []))


@override_settings(WEBPUSH_PRIVATE_KEY=KEY)
class PushTests(ErpTestCase):
    def setUp(self):
        patcher = patch('apps.notifications.webpush.http.request', return_value=(201, b''))
        self.http = patcher.start()
        self.addCleanup(patcher.stop)

    def device(self, user, name='a'):
        return PushDevice.objects.create(
            user=user,
            digest=PushDevice.digest_of(ADDRESS + name),
            endpoint=ADDRESS + name,
            p256dh=RECEIVER,
            auth=AUTH,
            label=name,
        )

    def post(self, name, data=None):
        return self.client.post(reverse(f'erp:{name}'), json.dumps(data or {}), content_type='application/json')

    def subscribe(self, name='a', **keys):
        return self.post('push_save', {'endpoint': ADDRESS + name, 'keys': {'p256dh': RECEIVER, 'auth': AUTH, **keys}})

    def alerted(self, work):
        """Names of the devices called while ``work`` runs."""
        self.http.reset_mock()
        with self.captureOnCommitCallbacks(execute=True):
            work()
        return sorted(call.args[1].removeprefix(ADDRESS) for call in self.http.call_args_list)

    def test_a_browser_registers_once_and_follows_the_signed_in_person(self):
        self.login(self.staff)
        self.assertEqual(self.subscribe().status_code, 200)
        self.assertEqual(self.subscribe().status_code, 200)
        self.login(self.admin)
        self.subscribe()
        self.assertEqual(PushDevice.objects.get().user, self.admin)

    def test_registration_refuses_strangers_and_bad_data(self):
        self.assertEqual(self.subscribe().status_code, 302)
        self.login(self.staff)
        self.assertEqual(self.subscribe(auth='AAAA').status_code, 400)
        for data in (
            {},
            [],
            {'endpoint': 3},
            {'endpoint': 'https://10.0.0.1/', 'keys': {'p256dh': RECEIVER, 'auth': AUTH}},
        ):
            self.assertEqual(self.post('push_save', data).status_code, 400)
        self.assertEqual(self.client.get(reverse('erp:push_save')).status_code, 405)
        with override_settings(WEBPUSH_PRIVATE_KEY=''):
            self.assertEqual(self.subscribe().status_code, 400)
        self.assertFalse(PushDevice.objects.exists())

    def test_the_oldest_devices_give_way(self):
        self.login(self.staff)
        for n in range(12):
            self.subscribe(f'n{n}')
        self.assertEqual(PushDevice.objects.count(), 10)
        self.assertFalse(PushDevice.objects.filter(endpoint__endswith='/n0').exists())
        self.assertTrue(PushDevice.objects.filter(endpoint__endswith='/n11').exists())

    def test_every_source_of_notifications_reaches_only_its_recipients(self):
        self.device(self.staff, 'staff')
        self.device(self.admin, 'admin')
        self.assertEqual(self.alerted(lambda: notify([self.staff], 'Titre', 'Texte', link='/erp/')), ['staff'])
        self.assertEqual(
            self.alerted(lambda: Notification.objects.create(user=self.admin, title='T', message='M')), ['admin']
        )
        rows = [Notification(user=u, title='T', message='M') for u in (self.admin, self.staff)]
        self.assertEqual(self.alerted(lambda: Notification.objects.bulk_create(rows)), ['admin', 'staff'])

    def test_preferences_are_separate_for_devices_and_the_application(self):
        self.device(self.staff)
        choice = NotificationPreference.objects.create(user=self.staff, category=Category.HR, in_app=False, push=True)
        send = lambda: notify([self.staff], 'T', 'M', category=Category.HR)  # noqa: E731
        self.assertEqual(self.alerted(send), ['a'])
        self.assertFalse(Notification.objects.exists())
        choice.push = False
        choice.save()
        self.assertEqual(self.alerted(send), [])
        self.assertEqual(self.alerted(lambda: notify([self.staff], 'T', 'M')), ['a'])

    def test_a_message_alerts_the_others_without_its_text(self):
        self.device(self.staff, 'staff')
        self.device(self.admin, 'admin')
        talk = Conversation.objects.create(subject='Planning', created_by=self.admin)
        talk.participants.set([self.admin, self.staff])
        self.login(self.admin)
        with (
            patch('apps.notifications.tasks.webpush.send', return_value=201) as send,
            self.captureOnCommitCallbacks(execute=True),
        ):
            self.client.post(reverse('dashboard:conversation_detail', args=[talk.pk]), {'body': 'Salaire confidentiel'})
        send.assert_called_once()
        self.assertEqual(send.call_args.args[0], ADDRESS + 'staff')
        self.assertNotIn('Salaire', str(send.call_args))

    def test_the_payload_is_encrypted_and_its_link_stays_on_the_site(self):
        self.device(self.staff)
        for link, expected in (
            ('/erp/agenda/', '/erp/agenda/'),
            ('https://evil.test/', '/dashboard/notifications/'),
            ('//evil.test/', '/dashboard/notifications/'),
            ('', '/dashboard/notifications/'),
        ):
            with patch('apps.notifications.webpush.encrypt', return_value=b'x') as encrypt:
                self.alerted(lambda: notify([self.staff], 'T' * 190, 'é' * 5000, link=link))
            payload = json.loads(encrypt.call_args.args[0])
            self.assertEqual(payload['url'], expected)
            self.assertLess(len(encrypt.call_args.args[0]), 3000)
        self.alerted(lambda: notify([self.staff], 'Secret', 'Texte'))
        self.assertNotIn(b'Secret', self.http.call_args.kwargs['body'])

    def test_delivery_outcomes(self):
        self.device(self.staff)
        send = lambda: notify([self.staff], 'T', 'M')  # noqa: E731
        self.alerted(send)
        self.assertIsNotNone(PushDevice.objects.get().last_sent_at)
        for outcome in (
            {'return_value': (500, b'')},
            {'return_value': (403, b'')},
            {'side_effect': http.UnsafeAddress('x')},
        ):
            self.http.configure_mock(**{'side_effect': None, **outcome})
            with self.assertLogs('apps.notifications.tasks', 'WARNING') as logs:
                self.alerted(send)
            self.assertNotIn(ADDRESS, ''.join(logs.output))
            self.assertTrue(PushDevice.objects.exists())
        self.http.configure_mock(side_effect=None, return_value=(410, b''))
        self.alerted(send)
        self.assertFalse(PushDevice.objects.exists())

    def test_signing_out_forgets_this_device_only(self):
        self.device(self.staff, 'phone')
        self.login(self.staff)
        self.subscribe('desk')
        self.client.post(reverse('accounts:logout'))
        self.assertEqual(list(PushDevice.objects.values_list('label', flat=True)), ['phone'])

    def test_closing_sessions_and_suspending_forget_devices(self):
        self.device(self.staff, 'phone')
        self.login(self.staff)
        self.subscribe('desk')
        end_sessions(self.staff, except_key=self.client.session.session_key)
        self.assertEqual(PushDevice.objects.get().endpoint, ADDRESS + 'desk')
        self.staff.is_active = False
        self.staff.save()
        self.assertFalse(PushDevice.objects.exists())

    def test_devices_are_managed_by_their_owner(self):
        mine, theirs = self.device(self.staff, 'mine'), self.device(self.admin, 'theirs')
        self.login(self.staff)
        self.assertEqual(self.client.post(reverse('erp:push_remove', args=[theirs.pk])).status_code, 404)
        self.client.post(reverse('erp:push_remove', args=[mine.pk]))
        self.assertEqual(PushDevice.objects.get(), theirs)
        self.assertEqual(self.post('push_test').status_code, 404)
        self.subscribe('desk')
        self.assertEqual(self.post('push_test').status_code, 200)
        self.assertEqual(self.http.call_args.args[1], ADDRESS + 'desk')
        self.http.return_value = (500, b'')
        self.assertContains(self.post('push_test'), 'injoignable', status_code=502)
        self.post('push_forget', {'endpoint': ADDRESS + 'desk'})
        self.assertFalse(PushDevice.objects.filter(user=self.staff).exists())

    def test_screens(self):
        page = reverse('erp:notification_preferences')
        self.login(self.staff)
        response = self.client.get(page)
        self.assertContains(response, 'js/push.js')
        self.assertNotContains(response, KEY)
        self.client.post(page, {'hr-in_app': 'on', 'hr-push': 'on'})
        saved = NotificationPreference.objects.get(user=self.staff, category='hr')
        self.assertEqual((saved.in_app, saved.email, saved.push), (True, False, True))
        self.assertFalse(NotificationPreference.objects.get(user=self.staff, category='message').push)
        with override_settings(WEBPUSH_PRIVATE_KEY=''):
            response = self.client.get(page)
        self.assertContains(response, 'Pas encore configurées')
        self.assertNotContains(response, 'js/push.js')
        self.client.logout()
        worker = self.client.get('/sw.js')
        self.assertEqual(worker.status_code, 200)
        self.assertIn('javascript', worker['Content-Type'])
        self.assertIn('no-cache', worker['Cache-Control'])
