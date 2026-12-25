import contextlib
import gzip
import json
import os
import pathlib
import re
import sqlite3
import subprocess
import sys
import tempfile
from io import StringIO
from unittest import mock

from django.conf import settings
from django.core.cache import cache
from django.core.management import CommandError, call_command
from django.urls import get_resolver, reverse

from apps.accounts.models import User
from apps.accounting import documents
from apps.crm.models import Lead
from apps.erp import integrity
from apps.erp.management.commands.copy_to_mysql import in_use
from apps.products.models import Product
from apps.clients.models import Client
from apps.dashboard.models import Visite
from apps.website.models import Contact, Feedback, Quote

from .base import ErpTestCase

UNUSED_TEMPLATES = 'templates/services/'      # screens of an application that no address serves


def url_names(resolver, prefix=''):
    for pattern in resolver.url_patterns:
        if hasattr(pattern, 'url_patterns'):
            yield from url_names(pattern, prefix + (f'{pattern.namespace}:' if pattern.namespace else ''))
        elif pattern.name:
            yield prefix + pattern.name


class LinkTests(ErpTestCase):
    def test_every_address_named_in_a_template_exists(self):
        known, missing = set(url_names(get_resolver())), set()
        for folder in ('templates', 'apps'):
            for path in (settings.BASE_DIR / folder).rglob('*.html'):
                name = path.relative_to(settings.BASE_DIR).as_posix()
                if not name.startswith(UNUSED_TEMPLATES):
                    missing |= {(name, used) for used in re.findall(r"\{%\s*url\s+['\"]([\w:.-]+)['\"]", path.read_text())
                                if used not in known}
        self.assertEqual(missing, set())


class PublicSiteTests(ErpTestCase):
    def setUp(self):
        cache.clear()

    def test_public_pages_open_for_a_visitor(self):
        for name in ('home', 'about', 'services', 'service_codega', 'service_cga_design', 'service_formation',
                     'service_cga_network', 'portfolio', 'contact', 'quote', 'job_listings', 'internship_listings',
                     'job_application', 'internship_application', 'newsletter', 'feedback_list', 'feedback_create'):
            with self.subTest(name):
                response = self.client.get(reverse(f'website:{name}'))
                self.assertEqual(response.status_code, 200)
                self.assertContains(response, 'dist/public')

    def test_a_refused_consent_stops_visit_tracking(self):
        self.client.cookies['cga_consent'] = 'no'
        self.client.get(reverse('website:home'))
        self.assertFalse(Visite.objects.exists())
        self.client.cookies['cga_consent'] = 'yes'
        self.client.get(reverse('website:home'))
        self.assertTrue(Visite.objects.exists())

    def test_an_incomplete_message_is_refused_with_its_reasons(self):
        response = self.client.post(reverse('website:contact'), {'name': 'A'})
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'errorlist')
        self.assertFalse(Contact.objects.exists())


class HealthTests(ErpTestCase):
    def test_reports_each_dependency(self):
        response = self.client.get('/health/')
        self.assertEqual((response.status_code, response.json()), (200, {'status': 'ok', 'database': 'ok', 'cache': 'ok'}))

    def test_a_dead_database_answers_503_without_details(self):
        with mock.patch('apps.erp.health.database', side_effect=RuntimeError('password=secret')), self.assertLogs('apps.erp.health'):
            response = self.client.get('/health/')
        self.assertEqual(response.status_code, 503)
        self.assertNotContains(response, 'secret', status_code=503)


class RequestHandlingTests(ErpTestCase):
    def setUp(self):
        self.contact = Contact.objects.create(name='Ada', email='ada@example.test', subject='Site', message='Bonjour')
        self.other = Contact.objects.create(name='Bea', email='bea@example.test', subject='Site', message='Bonjour')
        self.quote = Quote.objects.create(contact_name='Ada', email='ada@example.test', project_title='Site', project_description='x')
        self.feedback = Feedback.objects.create(name='Ada', email='ada@example.test', subject='Avis', message='Bien', rating=5)

    def post(self, name, *args, **data):
        return self.client.post(reverse(f'dashboard:{name}', args=args), data)

    def test_pages_open(self):
        self.login(self.admin)
        for name, record in (('contact', self.contact), ('quote', self.quote), ('feedback', self.feedback)):
            self.assertEqual(self.client.get(reverse(f'dashboard:{name}_list')).status_code, 200)
            self.assertEqual(self.client.get(reverse(f'dashboard:{name}_detail', args=[record.pk])).status_code, 200)

    def test_delete_keeps_the_lead(self):
        self.login(self.admin)
        leads = Lead.objects.count()
        self.post('contact_delete', self.contact.pk)
        self.post('quote_delete', self.quote.pk)
        self.post('feedback_delete', self.feedback.pk)
        self.assertEqual((Contact.objects.count(), Quote.objects.count(), Feedback.objects.count()), (1, 0, 0))
        self.assertEqual(Lead.objects.count(), leads)

    def test_delete_needs_post_and_the_right_permission(self):
        self.login(self.admin)
        self.assertEqual(self.client.get(reverse('dashboard:contact_delete', args=[self.contact.pk])).status_code, 405)
        self.login(self.staff)
        self.post('contact_delete', self.contact.pk)
        self.post('contact_bulk_delete', selected_ids=[self.contact.pk])
        self.post('contact_bulk_status', selected_ids=[self.contact.pk], new_status='closed')
        self.post('quote_delete', self.quote.pk)
        self.post('feedback_delete', self.feedback.pk)
        self.assertEqual((Contact.objects.filter(status='new').count(), Quote.objects.count(), Feedback.objects.count()), (2, 1, 1))

    def test_bulk_actions(self):
        self.login(self.admin)
        self.post('contact_bulk_status', selected_ids=[self.contact.pk], new_status='nonsense')
        self.assertFalse(Contact.objects.exclude(status='new').exists())
        self.post('contact_bulk_status', selected_ids=[self.contact.pk, 'x'], new_status='resolved')
        self.contact.refresh_from_db()
        self.other.refresh_from_db()
        self.assertEqual((self.contact.status, self.other.status), ('resolved', 'new'))
        self.post('contact_bulk_delete', selected_ids=[self.contact.pk, self.other.pk])
        self.assertFalse(Contact.objects.exists())

    def test_follow_up_refuses_unknown_values(self):
        self.login(self.admin)
        self.post('contact_detail', self.contact.pk, status='nonsense', priority='high', assigned_to='999999', notes='Rappeler')
        self.contact.refresh_from_db()
        self.assertEqual((self.contact.status, self.contact.priority, self.contact.assigned_to, self.contact.notes),
                         ('new', 'high', None, 'Rappeler'))
        self.post('quote_detail', self.quote.pk, estimated_price='1500,50')
        self.post('quote_detail', self.quote.pk, estimated_price='beaucoup', status='sent')
        self.quote.refresh_from_db()
        self.assertEqual((str(self.quote.estimated_price), self.quote.status), ('1500.50', 'sent'))


class AdoptionTests(ErpTestCase):
    def adopt(self, *args):
        out = StringIO()
        call_command('adopt_legacy', *args, stdout=out, stderr=out)
        return out.getvalue()

    def setUp(self):
        self.contact = Contact.objects.create(name='Ada', email='ada@example.test', subject='Site', message='Bonjour')
        Lead.objects.all().delete()       # as if the message predated the CRM
        Product.objects.all().delete()

    def test_dry_run_saves_nothing(self):
        self.assertIn('leads: 1 created', self.adopt('--dry-run'))
        self.assertFalse(Lead.objects.exists() or Product.objects.exists())

    def test_adopts_once_and_keeps_dates(self):
        self.adopt()
        lead = Lead.objects.get()
        self.assertEqual((lead.contact_request, lead.created_at), (self.contact, self.contact.created_at))
        self.assertEqual(Product.objects.get(slug='b-shule').legal_entity, 'separate')
        self.assertEqual(documents.discrepancies(), [])
        self.assertIn('leads: 0 created', self.adopt())
        self.assertEqual((Lead.objects.count(), Product.objects.count()), (1, 3))


class IntegrityTests(ErpTestCase):
    def test_finds_losses_and_changes_but_accepts_new_rows(self):
        client = Client.objects.create(name='Client A', email='a@example.test')
        before = integrity.snapshot()
        extra = Client.objects.create(name='Client B', email='b@example.test')
        problems, grown = integrity.compare(before, integrity.snapshot())
        self.assertEqual(problems, [])
        self.assertTrue(any(line.startswith(Client._meta.db_table) for line in grown))
        extra.delete()
        client.delete()
        self.assertTrue(integrity.compare(before, integrity.snapshot())[0])

    def test_command_fails_on_a_difference(self):
        Client.objects.create(name='Client A', email='a@example.test')
        with tempfile.TemporaryDirectory() as folder:
            path = pathlib.Path(folder) / 'before.json'
            call_command('verify_data', save=str(path), stdout=StringIO())
            call_command('verify_data', compare=str(path), stdout=StringIO())
            saved = json.loads(path.read_text())
            saved[Client._meta.db_table]['rows'] += 1
            path.write_text(json.dumps(saved))
            with self.assertRaises(CommandError):
                call_command('verify_data', compare=str(path), stdout=StringIO(), stderr=StringIO())


class CopyGuardTests(ErpTestCase):
    def test_a_new_database_passes_and_a_used_one_does_not(self):
        accounts = set(User.objects.values_list('username', flat=True))
        self.assertEqual(in_use(accounts), [])
        self.assertEqual(in_use(accounts - {'staff'}), ['user staff'])
        Client.objects.create(name='Client A', email='a@example.test')
        self.assertTrue(in_use(accounts))

    def test_refuses_a_target_that_is_not_mysql(self):
        with self.assertRaisesMessage(CommandError, 'DB_ENGINE=mysql'):
            call_command('copy_to_mysql', 'missing.sqlite3')


class BackupTests(ErpTestCase):
    def test_writes_a_readable_private_copy_and_keeps_the_latest(self):
        with tempfile.TemporaryDirectory() as folder:
            folder = pathlib.Path(folder)
            for day in ('20200101-000000', '20200102-000000'):
                (folder / f'db-{day}.sqlite3.gz').write_bytes(b'')
            call_command('backup', str(folder), keep=2, no_media=True, stdout=StringIO())
            files = sorted(folder.iterdir())
            self.assertEqual([f.name[:11] for f in files[:1]], ['db-20200102'])
            self.assertEqual(len(files), 2)
            self.assertEqual(files[-1].stat().st_mode & 0o077, 0)
            restored = folder / 'restored.sqlite3'
            restored.write_bytes(gzip.decompress(files[-1].read_bytes()))
            with contextlib.closing(sqlite3.connect(restored)) as database:
                self.assertGreater(database.execute('SELECT COUNT(*) FROM django_migrations').fetchone()[0], 0)

    def test_refuses_a_published_folder(self):
        with self.assertRaises(CommandError):
            call_command('backup', str(pathlib.Path(settings.MEDIA_ROOT) / 'backups'), stdout=StringIO())


class ProductionSettingsTests(ErpTestCase):
    """In a process of its own: settings are read once per process."""

    CODE = ("from django.conf import settings as s; print(s.DEBUG, s.SECURE_SSL_REDIRECT, s.SESSION_COOKIE_SECURE, "
            "s.CSRF_COOKIE_SECURE, s.SECURE_PROXY_SSL_HEADER[1], s.CELERY_TASK_ALWAYS_EAGER, s.STORAGES['staticfiles']['BACKEND'])")

    def start(self, **values):
        environment = {'PATH': os.environ['PATH'], 'CGA_ENV_FILE': os.devnull, 'DJANGO_ALLOWED_HOSTS': 'example.test',
                       'DJANGO_SETTINGS_MODULE': 'main.settings.production', **values}
        return subprocess.run([sys.executable, '-c', self.CODE], cwd=settings.BASE_DIR, env=environment, capture_output=True, text=True)

    def test_safe_whatever_the_debug_variable_says(self):
        for debug in ('True', 'False'):
            result = self.start(DJANGO_SECRET_KEY='x' * 60, DJANGO_DEBUG=debug)
            self.assertEqual(result.stdout.strip(),
                             'False True True True https False main.storage.ForgivingManifestStaticFilesStorage', result.stderr)

    def test_refuses_to_start_without_a_secret_key(self):
        self.assertIn('DJANGO_SECRET_KEY must be set', self.start().stderr)
