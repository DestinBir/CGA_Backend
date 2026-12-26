"""The demonstration records cover the ERP, stay harmless, and can be taken away exactly."""

from io import StringIO
from pathlib import Path
from tempfile import mkdtemp
from unittest.mock import patch

from django.apps import apps
from django.contrib.contenttypes.models import ContentType
from django.core import mail
from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import TestCase, override_settings

from apps.access.models import AuditLog
from apps.accounting.documents import discrepancies
from apps.accounting.models import JournalLine
from apps.accounts.models import User
from apps.clients.models import Client
from apps.crm.models import Interaction, Lead, Organization
from apps.erp.demo_records import remember, silence, snapshot, tables
from apps.erp.models import DemoRecord
from apps.integrations.models import ApiKey, WebhookEndpoint
from apps.work.models import ProjectTask

MEDIA = mkdtemp(prefix='cga-demo-test-')


def contents():
    return {m._meta.label: sorted(map(repr, m._base_manager.values_list())) for m in tables()}


def files():
    return [p for p in Path(MEDIA).rglob('*') if p.is_file()]


@override_settings(DEBUG=True, MEDIA_ROOT=MEDIA)
class DemoErpTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        with override_settings(DEBUG=True, MEDIA_ROOT=MEDIA):
            cls.real = Client.objects.bulk_create(
                [
                    Client(
                        customer_code='REEL',
                        name='Client réel',
                        email='reel@example.invalid',
                        phone='',
                        contact_person='Contact',
                    )
                ]
            )[0]
            cls.before = contents()
            with patch('apps.integrations.services._queue') as queue:
                call_command('seed_demo_data', stdout=StringIO())
            cls.webhooks = queue.call_count
            cls.sent = len(mail.outbox)

    def test_every_business_module_has_records(self):
        for label in (
            'hr.Employee',
            'hr.LeaveRequest',
            'recruitment.Interview',
            'work.ProjectTask',
            'accounting.SupplierBill',
            'accounting.PayrollRun',
            'crm.Opportunity',
            'products.Release',
            'subscriptions.Subscription',
            'training.Enrollment',
            'startups.StartupKPI',
            'intern_ops.InternAttendance',
            'documents.DocumentVersion',
            'communications.Audience',
            'api_management.Integration',
            'organization.Branch',
        ):
            self.assertTrue(apps.get_model(label).objects.exists(), label)

    def test_the_ledger_agrees_and_cash_is_never_negative(self):
        self.assertEqual(list(discrepancies()), [])
        balance = 0
        for debit, credit in (
            JournalLine.objects.filter(account__code='571')
            .order_by('entry__date', 'entry_id')
            .values_list('debit', 'credit')
        ):
            balance += debit - credit
            self.assertGreaterEqual(balance, 0)

    def test_nothing_leaves_and_nothing_opens_a_door(self):
        self.assertEqual((self.sent, self.webhooks), (0, 0))
        people = User.objects.filter(username__startswith='demo.')
        self.assertEqual(people.count(), 11)
        self.assertFalse(any(u.has_usable_password() or u.is_superuser or u.is_staff for u in people))
        self.assertFalse(ApiKey.objects.filter(revoked_at=None).exists())
        self.assertFalse(WebhookEndpoint.objects.filter(is_active=True).exists())

    def test_removal_restores_every_table(self):
        written = files()
        self.assertTrue(written)
        with self.captureOnCommitCallbacks(execute=True):
            call_command('seed_demo_data', '--remove', stdout=StringIO())
        after = contents()
        self.assertEqual([k for k in after if after[k] != self.before[k]], [])
        self.assertFalse(DemoRecord.objects.exists())
        for path in written:  # the files go with the rows; other tests need them back only as rows
            self.assertFalse(path.exists(), path)

    def test_removal_refuses_when_someone_built_on_the_records(self):
        organization = Organization.objects.filter(name__startswith='[Démo]').first()
        call = Interaction.objects.create(
            kind='call', subject='Vrai appel', occurred_at='2026-01-05T10:00Z', organization=organization
        )
        with self.assertRaisesMessage(CommandError, 'crm.Interaction (1)'):
            call_command('seed_demo_data', '--remove', stdout=StringIO())
        self.assertTrue(Organization.objects.filter(pk=organization.pk).exists())
        call_command('seed_demo_data', '--remove', '--with-linked', stdout=StringIO())
        self.assertFalse(Interaction.objects.filter(pk=call.pk).exists())
        self.assertTrue(Client.objects.filter(pk=self.real.pk).exists())

    def test_a_real_task_only_loses_its_link_to_a_demo_person(self):
        lead = Lead.objects.create(name='Vrai prospect', owner=User.objects.get(username='demo.marketing'))
        call_command('seed_demo_data', '--remove', stdout=StringIO())
        lead.refresh_from_db()
        self.assertIsNone(lead.owner)
        self.assertFalse(ProjectTask.objects.exists())

    def test_reading_a_demo_record_neither_blocks_removal_nor_loses_the_audit_trail(self):
        organization = Organization.objects.filter(name__startswith='[Démo]').first()
        seen = AuditLog.objects.create(
            action='view', content_type=ContentType.objects.get_for_model(organization), object_id=str(organization.pk)
        )
        call_command('seed_demo_data', '--remove', stdout=StringIO())
        self.assertTrue(AuditLog.objects.filter(pk=seen.pk).exists())

    def test_a_failure_leaves_neither_rows_nor_files(self):
        call_command('seed_demo_data', '--remove', stdout=StringIO())
        kept = files()
        with patch('main.demo.ErpDemo.books', side_effect=RuntimeError('panne')), self.assertRaises(RuntimeError):
            call_command('seed_demo_data', stdout=StringIO())
        self.assertFalse(DemoRecord.objects.exists())
        self.assertFalse(User.objects.filter(username__startswith='demo.').exists())
        self.assertEqual(sorted(files()), sorted(kept))


class DemoRecordTests(TestCase):
    def test_only_new_rows_are_recorded(self):
        Lead.objects.create(name='Avant')
        with silence():
            before = snapshot()
            lead = Lead.objects.create(name='Après')
            remember(before)
        self.assertEqual(
            list(DemoRecord.objects.filter(model='crm.Lead').values_list('object_pk', flat=True)), [str(lead.pk)]
        )

    @override_settings(DEBUG=False)
    def test_removal_is_refused_outside_development(self):
        with self.assertRaises(CommandError):
            call_command('seed_demo_data', '--remove', stdout=StringIO())
