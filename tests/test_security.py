import re

from django.core import mail
from django.core.cache import cache
from django.test import override_settings
from django.urls import reverse
from django.utils import timezone

from apps.accounts.models import PasswordResetCode, User
from apps.access import services, totp
from apps.access.models import PermissionChange, Role, UserRole, UserSession
from apps.clients.models import Client
from apps.projects.models import Project

from .base import ErpTestCase


class Base(ErpTestCase):
    def setUp(self):
        cache.clear()

    def sign_in(self, user, **extra):
        return self.client.post(reverse('accounts:login'), {'username': user.username, 'password': self.PASSWORD, **extra})

    def signed_in(self):
        return '_auth_user_id' in self.client.session

    def do(self, person, name, **data):
        return self.client.post(reverse('access:user_action', args=[person.pk, name]), data)


class TwoFactorTests(Base):
    def enable(self, user):
        secret = totp.begin_setup(user)
        now = timezone.now().timestamp()
        self.assertTrue(totp.verify(user, totp._code(secret, int(now // 30) - 1)))
        return totp._code(secret, int(now // 30))

    def test_password_alone_does_not_sign_in(self):
        code = self.enable(self.staff)
        self.assertRedirects(self.sign_in(self.staff), reverse('accounts:two_factor'))
        self.assertFalse(self.signed_in())
        self.assertEqual(self.client.get(reverse('access:me')).status_code, 302)
        self.client.post(reverse('accounts:two_factor'), {'code': '000000'})
        self.assertFalse(self.signed_in())
        self.client.post(reverse('accounts:two_factor'), {'code': code})
        self.assertTrue(self.signed_in())

    def test_code_and_recovery_code_work_once(self):
        code = self.enable(self.staff)
        self.assertTrue(totp.verify(self.staff, code))
        self.assertFalse(totp.verify(self.staff, code))
        backup = totp.new_recovery_codes(self.staff)[0]
        self.sign_in(self.staff)
        self.client.post(reverse('accounts:two_factor'), {'code': backup.lower()})
        self.assertTrue(self.signed_in())
        self.assertFalse(totp.use_recovery_code(self.staff, backup))

    def test_guessing_is_blocked_even_after_a_new_login(self):
        code = self.enable(self.staff)
        for _ in range(totp.ATTEMPTS):
            self.sign_in(self.staff)
            self.client.post(reverse('accounts:two_factor'), {'code': '000000'}, REMOTE_ADDR=f'198.51.100.{_ + 1}')
        self.client.post(reverse('accounts:two_factor'), {'code': code})
        self.assertFalse(self.signed_in())

    def test_pending_login_expires(self):
        code = self.enable(self.staff)
        self.sign_in(self.staff)
        session = self.client.session
        session['two_factor_login'] = {**session['two_factor_login'], 'at': 0}
        session.save()
        self.client.post(reverse('accounts:two_factor'), {'code': code})
        self.assertFalse(self.signed_in())

    def test_setup_page_flow(self):
        self.login(self.staff)
        self.client.post(reverse('access:two_factor', args=['start']))
        page = self.client.get(reverse('access:me'))
        secret = page.context['secret']
        self.assertContains(page, '<svg')
        code = totp._code(secret, int(timezone.now().timestamp() // 30))
        response = self.client.post(reverse('access:two_factor', args=['confirm']), {'code': code})
        self.assertEqual(len(response.context['codes']), 8)
        self.assertNotContains(self.client.get(reverse('access:me')), secret)
        self.client.post(reverse('access:two_factor', args=['disable']), {'code': '123'})
        self.assertTrue(totp.is_enabled(self.staff))
        self.client.post(reverse('access:two_factor', args=['disable']), {'code': response.context['codes'][0]})
        self.assertFalse(totp.is_enabled(self.staff))

    @override_settings(TWO_FACTOR_REQUIRED_ROLES=['admin'])
    def test_required_role_must_set_it_up(self):
        self.login(self.admin)
        self.assertRedirects(self.client.get(reverse('erp:hub')), reverse('access:me'))
        self.login(self.staff)
        self.assertEqual(self.client.get(reverse('erp:hub')).status_code, 200)

    def test_remember_me_controls_session_length(self):
        self.sign_in(self.staff)
        self.assertTrue(self.client.session.get_expire_at_browser_close())
        self.client.logout()
        self.sign_in(self.staff, remember_me='on')
        self.assertFalse(self.client.session.get_expire_at_browser_close())


class PasswordResetTests(Base):
    def ask(self, email):
        with self.captureOnCommitCallbacks(execute=True):
            return self.client.post(reverse('accounts:forgot_password'), {'email': email}, follow=True)

    def test_same_answer_for_unknown_address(self):
        known = [str(m) for m in self.ask(self.staff.email).context['messages']]
        unknown = [str(m) for m in self.ask('nobody@example.test').context['messages']]
        self.assertEqual(known, unknown)
        self.assertEqual(len(mail.outbox), 1)

    def test_link_changes_password_once_and_ends_sessions(self):
        other = self.client_class()
        other.post(reverse('accounts:login'), {'username': 'staff', 'password': self.PASSWORD})
        self.ask(self.staff.email.upper())
        body = str(mail.outbox[0].alternatives[0][0] if mail.outbox[0].alternatives else mail.outbox[0].body)
        path = re.search(r'/accounts/password/reset/[^/"<]+/', body).group()
        new = 'Nouvelle-Phrase-88'
        weak = self.client.post(path, {'new_password1': '12345678', 'new_password2': '12345678'})
        self.assertEqual(weak.status_code, 200)
        self.assertRedirects(self.client.post(path, {'new_password1': new, 'new_password2': new}), reverse('accounts:login'))
        self.staff.refresh_from_db()
        self.assertTrue(self.staff.check_password(new))
        self.assertEqual(other.get(reverse('access:me')).status_code, 302)
        self.client.post(path, {'new_password1': 'Encore-Une-Autre-9', 'new_password2': 'Encore-Une-Autre-9'})
        self.staff.refresh_from_db()
        self.assertTrue(self.staff.check_password(new))

    def test_expired_and_superseded_links_are_refused(self):
        self.ask(self.staff.email)
        self.ask(self.staff.email)
        old, new = PasswordResetCode.objects.order_by('pk')
        self.assertFalse(old.is_valid)
        PasswordResetCode.objects.filter(pk=new.pk).update(expires_at=timezone.now())
        for reset in (old, new):
            url = reverse('accounts:reset_password', args=[reset.code])
            self.assertContains(self.client.get(url), 'expiré')
            self.client.post(url, {'new_password1': 'Nouvelle-Phrase-88', 'new_password2': 'Nouvelle-Phrase-88'})
        self.staff.refresh_from_db()
        self.assertTrue(self.staff.check_password(self.PASSWORD))

    def test_requests_are_limited(self):
        codes = [self.client.post(reverse('accounts:forgot_password'), {'email': 'x@example.test'}).status_code for _ in range(6)]
        self.assertEqual(codes[-1], 429)


class AdministrationTests(Base):
    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        cls.boss = cls.make_user('boss', 'direction')

    def test_pages_open_for_admin_and_not_for_staff(self):
        role = Role.objects.get(slug='finance')
        pages = [reverse('access:users'), reverse('access:user', args=[self.staff.pk]), reverse('access:roles'),
                 reverse('access:role', args=[role.pk]), reverse('access:role_edit', args=[role.pk]), reverse('access:role_create'),
                 reverse('access:matrix'), self.url('access', 'audit'), self.url('access', 'logs'), self.url('access', 'changes')]
        for user, status in ((self.admin, 200), (self.staff, 403)):
            self.login(user)
            for page in pages:
                with self.subTest(user=user.username, page=page):
                    self.assertEqual(self.client.get(page).status_code, status)

    def test_role_grant_denial_and_history(self):
        self.login(self.admin)
        role = Role.objects.get(slug='finance')
        self.do(self.staff, 'role-add', role=role.pk)
        self.assertTrue(User.objects.get(pk=self.staff.pk).allows('finance.manage_finance'))
        self.do(self.staff, 'override-add', **{'o-permission': 'finance.manage_finance', 'o-effect': 'deny', 'o-reason': 'Audit'})
        self.assertFalse(User.objects.get(pk=self.staff.pk).allows('finance.manage_finance'))
        self.assertContains(self.client.get(reverse('access:user', args=[self.staff.pk])), 'Refus individuel')
        self.do(self.staff, 'role-remove', id=UserRole.objects.get().pk)
        self.assertEqual(PermissionChange.objects.filter(user=self.staff).count(), 3)
        self.do(self.staff, 'role-add', role=role.pk, expires_at='2020-01-01T00:00')
        self.assertFalse(UserRole.objects.exists())

    def test_rule_on_one_record(self):
        client = Client.objects.create(name='C', email='c@example.test', phone='1')
        project = Project.objects.create(name='Alpha', client=client, description='x', budget=1, start_date=self.today, deadline=self.today)
        self.login(self.admin)
        options = self.client.get(reverse('access:rule_records', args=[self.staff.pk]), {'r-permission': 'projects.view_project'})
        self.assertContains(options, 'Alpha')
        self.do(self.staff, 'rule-add', **{'r-permission': 'projects.view_project', 'r-record': project.pk, 'r-effect': 'grant'})
        self.login(self.staff)
        self.assertEqual(self.client.get(self.url('projects', 'projects', 'detail', project.pk)).status_code, 200)

    def test_role_editor_saves_and_keeps_what_the_editor_cannot_grant(self):
        manager = Role.objects.create(name='Gestion des rôles', slug='gest')
        editor = self.make_user('editor')
        services.set_role_permissions(manager, ['access.view_role', 'access.manage_role', 'hr.view_employee'], self.admin)
        services.assign_role(editor, manager, self.admin)
        target = Role.objects.create(name='Cible', slug='cible')
        services.set_role_permissions(target, ['accounting.view_account'], self.admin)
        self.login(editor)
        url = reverse('access:role', args=[target.pk])
        self.client.post(url, {'permission': ['accounting.view_account', 'hr.view_employee']})
        self.assertEqual(set(target.permissions.values_list('codename', flat=True)), {'accounting.view_account', 'hr.view_employee'})
        self.client.post(url, {'permission': ['accounting.view_account', 'hr.view_employee', 'hr.view_salary']})
        self.assertFalse(target.permissions.filter(codename='hr.view_salary').exists())

    def test_role_life_cycle(self):
        self.login(self.admin)
        self.client.post(reverse('access:role_create'), {'name': 'Support', 'description': '', 'is_active': 'on'})
        role = Role.objects.get(slug='support')
        self.client.post(reverse('access:role_action', args=[Role.objects.get(slug='finance').pk, 'duplicate']))
        copy = Role.objects.get(name='Finance (copie)')
        self.assertEqual(copy.permissions.count(), Role.objects.get(slug='finance').permissions.count())
        self.client.post(reverse('access:role_action', args=[role.pk, 'delete']))
        self.client.post(reverse('access:role_action', args=[Role.objects.get(slug='finance').pk, 'delete']))
        self.assertFalse(Role.objects.filter(slug='support').exists())
        self.assertTrue(Role.objects.filter(slug='finance').exists())

    def test_suspension_ends_sessions(self):
        other = self.client_class()
        other.post(reverse('accounts:login'), {'username': 'staff', 'password': self.PASSWORD})
        self.assertEqual(UserSession.objects.filter(user=self.staff, ended_at=None).count(), 1)
        self.login(self.admin)
        self.do(self.staff, 'suspend', reason='Départ')
        self.assertEqual(other.get(reverse('access:me')).status_code, 302)
        self.assertFalse(UserSession.objects.filter(user=self.staff, ended_at=None).exists())
        self.do(self.admin, 'suspend', reason='x')
        self.admin.refresh_from_db()
        self.assertTrue(self.admin.is_active)

    def test_lesser_manager_cannot_take_over_an_admin(self):
        self.login(self.boss)
        self.assertEqual(self.client.get(reverse('dashboard:user_update', args=[self.admin.pk])).status_code, 403)
        for name in ('suspend', 'reset-password', 'reset-two-factor'):
            self.do(self.admin, name, reason='x')
        self.client.post(reverse('dashboard:user_bulk_status'), {'user_ids': [self.admin.pk], 'action': 'deactivate'})
        self.admin.refresh_from_db()
        self.assertTrue(self.admin.is_active)
        self.assertFalse(PasswordResetCode.objects.exists())
        self.assertEqual(self.do(self.staff, 'role-add', role=Role.objects.get(slug='admin').pk).status_code, 302)
        self.assertFalse(UserRole.objects.exists())

    def test_primary_role_change_is_recorded(self):
        self.staff.role = 'finance'
        self.staff.save()
        self.assertTrue(PermissionChange.objects.filter(user=self.staff, summary__contains='Rôle principal').exists())

    def test_sessions_of_others_need_the_permission(self):
        self.client_class().post(reverse('accounts:login'), {'username': 'admin', 'password': self.PASSWORD})
        session = UserSession.objects.get(user=self.admin)
        self.login(self.staff)
        self.do(self.admin, 'session-end', id=session.pk)
        self.assertEqual(self.do(self.admin, 'sessions-end').status_code, 403)
        session.refresh_from_db()
        self.assertIsNone(session.ended_at)


@override_settings(TRUSTED_PROXY_COUNT=1)
class ProxyTests(Base):
    def test_blocking_uses_the_address_written_by_the_proxy(self):
        for _ in range(5):
            self.client.post(reverse('accounts:login'), {'username': 'x', 'password': 'y'}, REMOTE_ADDR='127.0.0.1', HTTP_X_FORWARDED_FOR='203.0.113.9')
        def attempt(address):
            return self.client.post(reverse('accounts:login'), {'username': 'staff', 'password': self.PASSWORD},
                                    REMOTE_ADDR='127.0.0.1', HTTP_X_FORWARDED_FOR=address).status_code
        self.assertEqual(attempt('1.2.3.4, 203.0.113.9'), 429)
        self.assertEqual(attempt('203.0.113.10'), 302)
