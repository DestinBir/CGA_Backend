"""Regression tests of the security review of December 2026."""
import re
from unittest import mock

from django.contrib.auth.models import AnonymousUser
from django.core.cache import cache
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.http import HttpResponse
from django.test import RequestFactory, TestCase, override_settings
from django.urls import reverse

from apps.access import totp
from apps.access.models import Role, TwoFactorDevice, UserRole
from apps.accounts.models import User
from apps.accounts.services import send_reset
from apps.core.utils import crypto
from apps.core.utils.html import clean_email, clean_page
from apps.core.utils.ratelimit import rate_limit
from apps.core.utils.validators import validate_document_size, validate_public_document
from apps.dashboard.tracking import network_of
from apps.website.forms import QuoteForm
from apps.website.models import LegalPage, Newsletter

PASSWORD = 'Motdepasse-Tests-2026'
ATTACK = '<p>Bonjour <strong>vous</strong></p><script>alert(1)</script><img src="x" onerror="alert(1)"><a href="javascript:alert(1)">x</a>'


class Base(TestCase):
    def setUp(self):
        cache.clear()
        self.addCleanup(cache.clear)

    def user(self, role='employee', name=None, **extra):
        return User.objects.create_user(name or role, f'{name or role}@example.org', PASSWORD, role=role, **extra)


class HeaderTests(Base):
    def test_scripts_need_the_nonce_of_the_response(self):
        response = self.client.get(reverse('website:home'))
        policy = response['Content-Security-Policy']
        nonce = re.search(r"'nonce-([^']+)'", policy)[1]
        self.assertNotIn("script-src 'self' 'unsafe-inline'", policy)
        inline = re.findall(r'<script(?![^>]*\ssrc=)([^>]*)>', response.content.decode())
        self.assertTrue(inline)
        for attributes in inline:
            if 'application/ld+json' not in attributes:
                self.assertIn(f'nonce="{nonce}"', attributes)
        self.assertIn('camera=()', response['Permissions-Policy'])

    def test_no_template_has_an_inline_handler_or_a_script_without_nonce(self):
        from django.conf import settings
        for path in (settings.BASE_DIR / 'templates').rglob('*.html'):
            text = path.read_text()
            self.assertIsNone(re.search(r'\son(click|change|submit|focus|load|error|input)="', text), path)
            self.assertNotIn('<script>', text, path)

    def test_back_office_pages_are_not_kept_by_the_browser(self):
        self.client.force_login(self.user('direction'))
        self.assertIn('no-store', self.client.get(reverse('dashboard:home'))['Cache-Control'])


class EditorHtmlTests(Base):
    def test_cleaning_keeps_text_and_drops_code(self):
        for clean in (clean_page, clean_email):
            html = clean(ATTACK)
            self.assertIn('<strong>vous</strong>', html)
            for danger in ('<script', 'onerror', 'javascript:', 'alert(1)<'):
                self.assertNotIn(danger, html)
        self.assertIn('color:red', clean_email('<p style="color:red;position:fixed">x</p>').replace(' ', ''))
        self.assertNotIn('position', clean_email('<p style="color:red;position:fixed">x</p>'))

    def test_pages_show_cleaned_html(self):
        page = LegalPage.objects.filter(is_active=True).first()
        LegalPage.objects.filter(pk=page.pk).update(content=ATTACK)
        public = self.client.get(reverse('website:legal_page', args=[page.slug]))
        self.client.force_login(self.user('admin'))
        newsletter = Newsletter.objects.create(title='N', subject='S', content_html=ATTACK)
        for response in (public, self.client.get(reverse('dashboard:legal_page_detail', args=[page.pk])),
                         self.client.get(reverse('dashboard:newsletter_detail', args=[newsletter.pk]))):
            self.assertContains(response, '<strong>vous</strong>')
            self.assertNotContains(response, 'alert(1)</script>')
            self.assertNotContains(response, 'onerror')


class AnonymousTests(Base):
    def test_addresses_do_not_reveal_records_before_login(self):
        target = self.user()
        for name, pk in (('project_portfolio_create', 1), ('client_partner_create', 1), ('user_delete', target.pk), ('user_delete', 999999)):
            for call in (self.client.get, self.client.post):
                self.assertEqual(call(reverse(f'dashboard:{name}', args=[pk])).status_code, 302, name)
        self.assertTrue(User.objects.filter(pk=target.pk).exists())


class SecretTests(Base):
    def test_a_secret_from_another_key_is_never_returned_raw(self):
        token = crypto.encrypt_secret('valeur')
        self.assertEqual(crypto.decrypt_secret(token), 'valeur')
        with mock.patch.object(crypto, '_fernet', None), override_settings(SECRET_KEY='another-key' * 6):
            with self.assertLogs('apps.core.utils.crypto', 'ERROR'):
                self.assertEqual(crypto.decrypt_secret(token), '')

    def test_an_unreadable_two_factor_secret_accepts_no_code(self):
        user = self.user()
        totp.begin_setup(user)
        TwoFactorDevice.objects.update(encrypted_secret=b'gAAAAunreadable')
        with self.assertLogs('apps.core.utils.crypto', 'ERROR'):
            self.assertFalse(totp.verify(user, totp._code('', 1000), at=1000 * totp.STEP))


class SignInTests(Base):
    @override_settings(SECURITY_ACCOUNT_FAILURE_LIMIT=3, SECURITY_LOGIN_FAILURE_LIMIT=50)
    def test_guessing_one_account_from_many_addresses_is_blocked(self):
        self.user(name='cible')
        self.user(name='autre')
        def attempt(name, password, address):
            return self.client.post(reverse('accounts:login'), {'username': name, 'password': password}, REMOTE_ADDR=address)
        for n in range(3):
            self.assertEqual(attempt('cible', 'faux', f'198.51.100.{n + 1}').status_code, 200)
        self.assertEqual(attempt('CIBLE', PASSWORD, '198.51.100.9').status_code, 429)
        self.assertEqual(attempt('autre', PASSWORD, '198.51.100.9').status_code, 302)

    @override_settings(TWO_FACTOR_REQUIRED_ROLES=['finance'])
    def test_two_factor_covers_added_roles_and_private_files(self):
        user = self.user('employee')
        self.client.force_login(user)
        self.assertEqual(self.client.get(reverse('dashboard:inbox')).status_code, 200)
        UserRole.objects.create(user=user, role=Role.objects.get(slug='finance'))
        for path in (reverse('dashboard:inbox'), '/media/receipts/x.pdf'):
            self.assertRedirects(self.client.get(path), reverse('access:me'), fetch_redirect_response=False)

    def test_forced_password_change_still_allows_leaving(self):
        self.client.force_login(self.user(must_change_password=True))
        self.assertRedirects(self.client.get(reverse('dashboard:home')), reverse('accounts:password_change'), fetch_redirect_response=False)
        self.assertRedirects(self.client.post(reverse('accounts:logout')), '/', fetch_redirect_response=False)
        self.assertNotIn('_auth_user_id', self.client.session)

    @override_settings(DEBUG=False, SITE_URL='https://cga.example')
    def test_reset_link_ignores_the_host_header(self):
        user = self.user()
        with mock.patch('apps.core.notifications.email.send_email_async') as send:
            send_reset(user, RequestFactory().post('/', HTTP_HOST='localhost'))
        self.assertIn('https://cga.example/accounts/password/reset/', send.call_args.kwargs['html_message'])
        self.assertNotIn('localhost', send.call_args.kwargs['html_message'])

    def test_known_passwords_are_found_and_locked(self):
        user = self.user()
        with mock.patch('apps.accounts.management.commands.check_accounts.getpass', return_value=PASSWORD):
            call_command('check_accounts', stdout=mock.Mock())
            self.assertTrue(User.objects.get(pk=user.pk).has_usable_password())
            call_command('check_accounts', '--lock', stdout=mock.Mock())
        self.assertFalse(User.objects.get(pk=user.pk).has_usable_password())

    def test_new_installations_have_no_password_from_the_code(self):
        team = User.objects.filter(is_core_team=True)
        self.assertTrue(team)
        for person in team:
            self.assertFalse(person.has_usable_password())


class LimitAndUploadTests(Base):
    def test_rate_limit_blocks_after_the_maximum(self):
        view = rate_limit('essai', max_requests=2, period=60)(lambda request: HttpResponse('ok'))
        def call(address):
            request = RequestFactory().post('/', REMOTE_ADDR=address)
            request.user = AnonymousUser()
            return view(request).status_code
        self.assertEqual([call('203.0.113.1') for _ in range(4)], [200, 200, 429, 429])
        self.assertEqual(call('203.0.113.2'), 200)

    def test_renamed_and_unknown_files_are_refused(self):
        with self.assertRaises(ValidationError):
            validate_document_size(SimpleUploadedFile('facture.pdf', b'<html><script>'))
        validate_document_size(SimpleUploadedFile('facture.pdf', b'%PDF-1.7'))
        for name in ('page.html', 'image.svg', 'virus.exe', 'sansextension'):
            with self.assertRaises(ValidationError):
                validate_public_document(SimpleUploadedFile(name, b'x'))

    def test_the_quote_form_refuses_a_web_page(self):
        form = QuoteForm({}, {'attachments': SimpleUploadedFile('page.html', b'<script>')})
        self.assertIn('attachments', form.errors)

    def test_location_lookup_sends_a_network_not_a_person(self):
        self.assertEqual(network_of('203.0.113.77'), '203.0.113.0')
        self.assertEqual(network_of('2001:db8:1:2::9'), '2001:db8:1::')
