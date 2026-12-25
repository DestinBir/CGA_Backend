from datetime import timedelta

from django.test import TestCase
from django.utils import timezone

from apps.accounts.models import User
from apps.erp.resource import get_resource


class ErpTestCase(TestCase):
    """Users by role and short helpers around the generic back-office routes."""

    PASSWORD = 'Motdepasse-Tests-2026'

    @classmethod
    def make_user(cls, username, role='employee', **extra):
        return User.objects.create_user(username, f'{username}@example.test', cls.PASSWORD, role=role, **extra)

    @classmethod
    def setUpTestData(cls):
        cls.admin = cls.make_user('admin', 'admin')
        cls.staff = cls.make_user('staff', 'employee')
        cls.today = timezone.localdate()

    def url(self, module, slug, name='list', *args):
        return get_resource(module, slug).url(name, *args)

    def login(self, user):
        self.client.force_login(user)

    def act(self, module, slug, obj, action, **data):
        return self.client.post(self.url(module, slug, 'action', obj.pk, action), data)

    def in_days(self, days):
        return self.today + timedelta(days=days)

    def assertSaved(self, response):
        if response.status_code != 302:
            form = response.context and response.context.get('form')
            self.fail(f'HTTP {response.status_code} {form.errors if form else ""}')
