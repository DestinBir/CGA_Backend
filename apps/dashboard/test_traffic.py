from datetime import timedelta
import json
import re
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from apps.dashboard.models import Visite


class TrafficTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(
            username='marketing', password='password', role='marketing'
        )
        self.client.force_login(self.user)
        Visite.objects.create(session_key='one', page_url='/services/', country='Congo', country_code='CD')
        Visite.objects.create(session_key='one', page_url='/about/', country='Congo', country_code='CD')
        Visite.objects.create(session_key='two', page_url='/services/')
        Visite.objects.create(session_key='noise', page_url='/dashboard/')

    @patch('apps.dashboard.middleware.AutoMarkOverdueMiddleware._check_overdue_invoices')
    def test_statistics_and_filters(self, _overdue):
        response = self.client.get(reverse('dashboard:traffic'))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context['visits_today'], 3)
        self.assertEqual(response.context['unique_visitors_30d'], 2)
        self.assertEqual(response.context['filtered_count'], 3)
        self.assertEqual(response.context['unknown_country_count'], 1)

        response = self.client.get(reverse('dashboard:traffic'), {'path': '/services/', 'country': 'Congo'})
        self.assertEqual(response.context['filtered_count'], 1)
        self.assertEqual(response.context['filtered_unique'], 1)
        self.assertEqual(response.context['top_pages'][0]['page_url'], '/services/')

    @patch('apps.dashboard.middleware.AutoMarkOverdueMiddleware._check_overdue_invoices')
    def test_date_filter_and_invalid_date(self, _overdue):
        tomorrow = (timezone.localdate() + timedelta(days=1)).isoformat()
        response = self.client.get(reverse('dashboard:traffic'), {'date_from': tomorrow})
        self.assertEqual(response.context['filtered_count'], 0)
        self.assertEqual(self.client.get(reverse('dashboard:traffic'), {'date_from': 'bad'}).status_code, 400)

    @patch('apps.dashboard.middleware.AutoMarkOverdueMiddleware._check_overdue_invoices')
    def test_access_restricted(self, _overdue):
        self.client.logout()
        self.assertEqual(self.client.get(reverse('dashboard:traffic')).status_code, 302)
        user = get_user_model().objects.create_user(username='employee', password='password', role='employee')
        self.client.force_login(user)
        self.assertEqual(self.client.get(reverse('dashboard:traffic')).status_code, 403)

    @patch('apps.dashboard.middleware.AutoMarkOverdueMiddleware._check_overdue_invoices')
    def test_dashboard_uses_public_visits_and_valid_chart_data(self, _overdue):
        response = self.client.get(reverse('dashboard:home'))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context['visits_today'], 3)
        self.assertEqual(response.context['unique_visitors_today'], 2)
        self.assertEqual(response.context['visits_month'], 3)
        self.assertEqual(response.context['top_pages'][0]['page_url'], '/services/')
        self.assertEqual(response.context['top_countries'][0]['count'], 2)
        match = re.search(
            r'<script id="visit-chart-data" type="application/json">(.*?)</script>',
            response.content.decode(),
        )
        self.assertIsNotNone(match)
        self.assertEqual(json.loads(match.group(1)), [0, 0, 0, 0, 0, 0, 3])
        self.assertContains(response, reverse('dashboard:traffic'))
        self.assertNotContains(response, reverse('dashboard:proforma_create'))
        self.assertNotContains(response, 'id="revenue-chart-data"')

    @patch('apps.dashboard.middleware.AutoMarkOverdueMiddleware._check_overdue_invoices')
    def test_dashboard_empty_traffic_and_finance_role(self, _overdue):
        Visite.objects.all().delete()
        response = self.client.get(reverse('dashboard:home'))
        self.assertEqual(response.context['visit_chart_data'], [0] * 7)
        self.assertContains(response, 'Aucune visite enregistrée')

        user = get_user_model().objects.create_user(username='finance', password='password', role='finance')
        self.client.force_login(user)
        response = self.client.get(reverse('dashboard:home'))
        self.assertEqual(response.status_code, 200)
        self.assertNotIn('visit_chart_data', response.context)
        self.assertNotContains(response, 'id="visit-chart-data"')
        self.assertNotContains(response, reverse('dashboard:traffic'))
        self.assertContains(response, reverse('dashboard:proforma_create'))
        self.assertContains(response, 'Encaissements mensuels')
        self.assertNotContains(response, reverse('dashboard:project_create'))


class TrackingIntegrationTests(TestCase):
    def setUp(self):
        cache.clear()

    @patch('apps.dashboard.tracking.resolve_country', return_value=('', ''))
    def test_public_page_creates_one_visit_per_session_and_path(self, _country):
        self.assertEqual(self.client.get(reverse('website:about')).status_code, 200)
        self.assertEqual(self.client.get(reverse('website:about')).status_code, 200)
        self.assertEqual(Visite.objects.filter(page_url='/about/').count(), 1)
