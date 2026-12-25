from django.urls import reverse

from apps.accounts.models import User
from apps.access.services import can
from apps.reporting.definitions import DOMAINS, REPORTS

from .base import ErpTestCase


class ReportTests(ErpTestCase):
    def test_every_domain_has_a_report(self):
        self.assertEqual(set(DOMAINS), {r.domain for r in REPORTS.values()})

    def test_every_report_opens_and_exports_without_data(self):
        self.login(self.admin)
        for slug in REPORTS:
            with self.subTest(slug):
                self.assertEqual(self.client.get(reverse('reporting:detail', args=[slug])).status_code, 200)
                for fmt in ('csv', 'xlsx', 'pdf'):
                    self.assertEqual(self.client.get(reverse('reporting:export', args=[slug, fmt])).status_code, 200)

    def test_reports_follow_permissions_for_every_role(self):
        for role, _label in User.ROLE_CHOICES:
            user = self.make_user(f'x-{role}', role)
            self.login(user)
            for report in REPORTS.values():
                with self.subTest(role=role, report=report.slug):
                    expected = 200 if can(user, report.view_code) else 403
                    self.assertEqual(self.client.get(reverse('reporting:detail', args=[report.slug])).status_code, expected)
