from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from ai_engine.models import PredictionModel, RiskAlert

User = get_user_model()


class AIViewTestMixin:
    def setUp(self):
        self.user = User.objects.create_user(
            username='testuser', password='pass12345', role='admin'
        )
        self.model = PredictionModel.objects.create(
            name='Revenue Predictor', model_type='revenue_forecast',
            description='Predicts revenue', version='1.0', is_active=True,
            accuracy=85.5,
        )
        self.alert = RiskAlert.objects.create(
            title='Budget Risk', description='Project over budget',
            severity='high', risk_score=75.0, is_resolved=False,
        )
        self.client.force_login(self.user)


class PredictionModelListViewTests(AIViewTestMixin, TestCase):
    def test_list_requires_login(self):
        self.client.logout()
        response = self.client.get(reverse('ai_engine:model_list'))
        self.assertEqual(response.status_code, 302)

    def test_list_returns_200(self):
        response = self.client.get(reverse('ai_engine:model_list'))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Revenue Predictor')

    def test_type_filter(self):
        response = self.client.get(reverse('ai_engine:model_list') + '?type=revenue_forecast')
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Revenue Predictor')


class PredictionModelDetailViewTests(AIViewTestMixin, TestCase):
    def test_detail_returns_200(self):
        response = self.client.get(reverse('ai_engine:model_detail', kwargs={'pk': self.model.pk}))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Revenue Predictor')
        self.assertContains(response, 'v1.0')


class PredictionModelCreateViewTests(AIViewTestMixin, TestCase):
    def test_create_returns_form(self):
        response = self.client.get(reverse('ai_engine:model_create'))
        self.assertEqual(response.status_code, 200)

    def test_create_post(self):
        response = self.client.post(reverse('ai_engine:model_create'), {
            'name': 'Risk Detector',
            'model_type': 'risk_detection',
            'description': 'Detects risks',
            'version': '1.0',
            'is_active': True,
        })
        self.assertEqual(response.status_code, 302)
        self.assertTrue(PredictionModel.objects.filter(name='Risk Detector').exists())


class PredictionModelUpdateViewTests(AIViewTestMixin, TestCase):
    def test_update_returns_form(self):
        response = self.client.get(reverse('ai_engine:model_edit', kwargs={'pk': self.model.pk}))
        self.assertEqual(response.status_code, 200)

    def test_update_post(self):
        response = self.client.post(reverse('ai_engine:model_edit', kwargs={'pk': self.model.pk}), {
            'name': 'Updated Predictor',
            'model_type': 'revenue_forecast',
            'description': 'Updated desc',
            'version': '2.0',
            'is_active': True,
        })
        self.assertEqual(response.status_code, 302)
        self.model.refresh_from_db()
        self.assertEqual(self.model.name, 'Updated Predictor')


class PredictionModelDeleteViewTests(AIViewTestMixin, TestCase):
    def test_delete_post(self):
        response = self.client.post(reverse('ai_engine:model_delete', kwargs={'pk': self.model.pk}))
        self.assertEqual(response.status_code, 302)
        self.assertFalse(PredictionModel.objects.filter(pk=self.model.pk).exists())


class RiskAlertListViewTests(AIViewTestMixin, TestCase):
    def test_list_returns_200(self):
        response = self.client.get(reverse('ai_engine:alert_list'))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Budget Risk')

    def test_severity_filter(self):
        response = self.client.get(reverse('ai_engine:alert_list') + '?severity=high')
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Budget Risk')

    def test_resolved_filter(self):
        response = self.client.get(reverse('ai_engine:alert_list') + '?resolved=false')
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Budget Risk')


class RiskAlertDetailViewTests(AIViewTestMixin, TestCase):
    def test_detail_returns_200(self):
        response = self.client.get(reverse('ai_engine:alert_detail', kwargs={'pk': self.alert.pk}))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Budget Risk')


class RiskAlertResolveViewTests(AIViewTestMixin, TestCase):
    def test_resolve_form(self):
        response = self.client.get(reverse('ai_engine:alert_resolve', kwargs={'pk': self.alert.pk}))
        self.assertEqual(response.status_code, 200)

    def test_resolve_post(self):
        response = self.client.post(
            reverse('ai_engine:alert_resolve', kwargs={'pk': self.alert.pk}),
            {'resolution_notes': 'Fixed the budget issue'},
        )
        self.assertEqual(response.status_code, 302)
        self.alert.refresh_from_db()
        self.assertTrue(self.alert.is_resolved)
        self.assertEqual(self.alert.resolution_notes, 'Fixed the budget issue')
