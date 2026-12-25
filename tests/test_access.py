from datetime import timedelta
from unittest.mock import patch

from django.core.exceptions import PermissionDenied, ValidationError
from django.urls import reverse
from django.utils import timezone

from apps.accounts.models import User
from apps.access import services, totp
from apps.access.catalog import catalog, sync
from apps.access.models import (
    AccessLog, AuditLog, Effect, Permission, PermissionChange, Role, UserPermissionOverride, UserRole, UserSession,
)
from apps.access.services import can
from apps.clients.models import Client
from apps.internships.models import Department

from .base import ErpTestCase


def perm(code):
    return Permission.objects.get(codename=code)


class PermissionResolutionTests(ErpTestCase):
    def test_role_grants_are_inherited(self):
        finance = self.make_user('fin', 'finance')
        self.assertTrue(can(finance, 'finance.manage_finance'))
        self.assertFalse(can(finance, 'hr.create_employee'))
        self.assertFalse(can(self.staff, 'finance.manage_finance'))

    def test_several_roles_add_up_and_expire(self):
        role = Role.objects.get(slug='hr_manager')
        assignment = services.assign_role(self.staff, role, self.admin, timezone.now() + timedelta(days=1))
        self.assertTrue(can(self.staff, 'hr.create_employee'))
        UserRole.objects.filter(pk=assignment.pk).update(expires_at=timezone.now() - timedelta(seconds=1))
        self.assertFalse(can(User.objects.get(pk=self.staff.pk), 'hr.create_employee'))

    def test_expiry_applies_to_an_already_cached_user(self):
        services.set_override(self.staff, perm('hr.create_employee'), Effect.GRANT, self.admin,
                              expires_at=timezone.now() + timedelta(minutes=5))
        self.assertTrue(can(self.staff, 'hr.create_employee'))
        with patch('django.utils.timezone.now', return_value=timezone.now() + timedelta(minutes=6)):
            self.assertFalse(can(self.staff, 'hr.create_employee'))

    def test_denial_beats_role_and_admin_role(self):
        other = self.make_user('admin2', 'admin')
        services.set_override(other, perm('finance.manage_finance'), Effect.DENY, self.admin)
        self.assertFalse(can(other, 'finance.manage_finance'))
        self.assertFalse(other.can_manage_finance)

    def test_individual_grant_extends_role(self):
        services.set_override(self.staff, perm('crm.manage_crm'), Effect.GRANT, self.admin, reason='Remplacement')
        self.assertTrue(self.staff.can_manage_crm)

    def test_object_rules(self):
        one, two = Department.objects.create(name='A1'), Department.objects.create(name='B1')
        code = perm('organization.update_department')
        services.set_object_rule(self.staff, code, one, Effect.GRANT, self.admin)
        self.assertTrue(can(self.staff, code.codename, one))
        self.assertFalse(can(self.staff, code.codename, two))
        services.set_object_rule(self.admin, code, two, Effect.DENY, self.make_user('root', is_superuser=True))
        self.assertFalse(can(self.admin, code.codename, two))
        self.assertTrue(can(self.admin, code.codename, one))

    def test_inactive_user_has_nothing(self):
        self.admin.is_active = False
        self.assertFalse(can(self.admin, 'finance.manage_finance'))

    def test_catalog_sync_keeps_administrator_choices(self):
        role = Role.objects.get(slug='finance')
        services.set_role_permissions(role, ['finance.manage_finance'], self.admin)
        sync()
        self.assertEqual(set(role.permissions.values_list('codename', flat=True)), {'finance.manage_finance'})

    def test_every_catalog_entry_is_stored(self):
        self.assertEqual(set(catalog()) - set(Permission.objects.values_list('codename', flat=True)), set())


class AdministrationTests(ErpTestCase):
    def test_no_escalation_beyond_own_permissions(self):
        for code in ('access.manage_permission', 'access.assign_role', 'access.manage_role'):
            services.set_override(self.staff, perm(code), Effect.GRANT, self.admin)
        target = self.make_user('target')
        with self.assertRaises(PermissionDenied):
            services.set_override(target, perm('finance.manage_finance'), Effect.GRANT, self.staff)
        with self.assertRaises(PermissionDenied):
            services.assign_role(target, Role.objects.get(slug='admin'), self.staff)
        with self.assertRaises(PermissionDenied):
            services.set_role_permissions(Role.objects.get(slug='employee'), ['finance.manage_finance'], self.staff)
        with self.assertRaises(PermissionDenied):
            services.set_override(self.staff, perm('organization.view_team'), Effect.GRANT, self.staff)

    def test_unprivileged_user_cannot_administer(self):
        with self.assertRaises(PermissionDenied):
            services.assign_role(self.staff, Role.objects.get(slug='admin'), self.staff)
        self.login(self.staff)
        self.client.get(self.url('organization', 'branches', 'create'))
        entry = AccessLog.objects.get(event='denied', user=self.staff)
        self.assertIn('organization.create_branch', entry.detail)

    def test_changes_are_recorded_and_append_only(self):
        services.set_override(self.staff, perm('crm.manage_crm'), Effect.GRANT, self.admin)
        change = PermissionChange.objects.get(user=self.staff)
        self.assertEqual(change.actor, self.admin)
        change.summary = 'falsifié'
        with self.assertRaises(ValidationError):
            change.save()
        with self.assertRaises(ValidationError):
            AuditLog.objects.first().delete()

    def test_past_expiry_refused(self):
        with self.assertRaises(ValidationError):
            services.set_override(self.staff, perm('crm.manage_crm'), Effect.GRANT, self.admin,
                                  expires_at=timezone.now() - timedelta(days=1))

    def test_suspension_ends_sessions(self):
        self.client.post(reverse('accounts:login'), {'username': 'staff', 'password': self.PASSWORD})
        self.assertEqual(UserSession.objects.filter(user=self.staff, ended_at=None).count(), 1)
        services.set_account_active(self.staff, False, self.admin, 'Départ')
        self.assertFalse(UserSession.objects.filter(user=self.staff, ended_at=None).exists())
        self.assertEqual(self.client.get(reverse('erp:hub')).status_code, 302)

    def test_last_admin_and_self_are_protected(self):
        with self.assertRaises(ValidationError):
            services.set_account_active(self.admin, False, self.admin)
        root = self.make_user('root', is_superuser=True)
        with self.assertRaises(ValidationError):
            services.set_account_active(self.admin, False, root)

    def test_superuser_sensitive_use_is_audited(self):
        root = self.make_user('root', is_superuser=True)
        services.authorize(root, 'access.manage_role')
        self.assertTrue(AuditLog.objects.filter(action='superuser.sensitive', actor=root).exists())


class LegacyViewTests(ErpTestCase):
    def test_denial_reaches_the_original_finance_pages(self):
        finance = self.make_user('fin', 'finance')
        self.login(finance)
        self.assertEqual(self.client.get(reverse('dashboard:invoice_list')).status_code, 200)
        services.set_override(finance, perm('finance.manage_finance'), Effect.DENY, self.admin)
        for name in ('dashboard:invoice_list', 'dashboard:transaction_list', 'finance:invoice_list'):
            self.assertNotEqual(self.client.get(reverse(name)).status_code, 200, name)


class EngineTests(ErpTestCase):
    def test_anonymous_is_sent_to_login(self):
        self.assertIn('/accounts/login/', self.client.get(self.url('organization', 'teams'))['Location'])

    def test_crud_is_enforced_and_audited(self):
        url = self.url('organization', 'branches', 'create')
        self.login(self.staff)
        self.assertEqual(self.client.get(url).status_code, 403)
        self.assertEqual(self.client.post(url, {'name': 'X', 'code': 'X', 'city': 'X', 'country': 'X'}).status_code, 403)
        self.login(self.admin)
        self.assertSaved(self.client.post(url, {'name': 'Goma', 'code': 'GOM', 'city': 'Goma', 'country': 'RDC'}))
        entry = AuditLog.objects.get(action='create', module='organization')
        self.assertEqual((entry.actor, entry.object_repr), (self.admin, 'Goma'))

    def test_exports_neutralise_formulas(self):
        from apps.organization.models import Branch
        Branch.objects.create(name='=HYPERLINK("http://x")', code='Z', city='Goma')
        self.login(self.admin)
        response = self.client.get(self.url('organization', 'branches', 'export', 'csv'))
        self.assertIn("'=HYPERLINK", response.content.decode('utf-8-sig'))
        for fmt, magic in (('xlsx', b'PK'), ('pdf', b'%PDF-')):
            body = self.client.get(self.url('organization', 'branches', 'export', fmt)).content
            self.assertTrue(body.startswith(magic), fmt)
        self.login(self.staff)
        self.assertEqual(self.client.get(self.url('organization', 'branches', 'export', 'csv')).status_code, 403)

    def test_open_redirect_is_refused(self):
        self.login(self.admin)
        response = self.client.post(self.url('organization', 'branches', 'create'), {
            'name': 'G', 'code': 'G', 'city': 'G', 'country': 'RDC', 'next': 'https://evil.example/'})
        self.assertTrue(response['Location'].startswith('/erp/'))


class PrivateMediaTests(ErpTestCase):
    def test_candidate_cv_is_private(self):
        import tempfile

        from django.core.files.uploadedfile import SimpleUploadedFile

        from apps.website.models import JobApplication
        with tempfile.TemporaryDirectory() as root, self.settings(MEDIA_ROOT=root):
            application = JobApplication.objects.create(
                full_name='Aline K', email='a@example.test', desired_position='Dev', cover_letter='x',
                cv=SimpleUploadedFile('cv.pdf', b'%PDF-1.4 secret'), applicant=self.make_user('aline', 'internship'))
            url = f'/media/{application.cv.name}'
            self.assertEqual(self.client.get(url).status_code, 404)
            self.login(self.staff)
            self.assertEqual(self.client.get(url).status_code, 403)
            for allowed in (self.admin, application.applicant):
                self.login(allowed)
                response = self.client.get(url)
                self.assertEqual(b''.join(response.streaming_content), b'%PDF-1.4 secret')
                self.assertIn('no-store', response['Cache-Control'])
            self.assertEqual(self.client.get('/media/unknown/file.pdf').status_code, 404)
            self.assertEqual(self.client.get('/media/avatars/../careers/cv/x.pdf').status_code, 404)


class TotpTests(ErpTestCase):
    def test_rfc_vector_and_replay(self):
        import base64
        secret = base64.b32encode(b'12345678901234567890').decode()
        self.assertEqual(totp._code(secret, 59 // 30), '287082')
        secret = totp.begin_setup(self.staff)
        code = totp._code(secret, 1_000_000)
        at = 1_000_000 * 30
        self.assertFalse(totp.verify(self.staff, '000000' if code != '000000' else '111111', at=at))
        self.assertTrue(totp.verify(self.staff, code, at=at))
        self.assertFalse(totp.verify(self.staff, code, at=at))
