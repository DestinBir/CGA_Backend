from django.contrib.auth import get_user_model
from django.test import TestCase, RequestFactory
from django.urls import reverse

from apps.services.models import Service, ServiceFeature

User = get_user_model()


class ServiceViewTestMixin:
    def setUp(self):
        self.user = User.objects.create_user(
            username='testuser', password='pass12345', role='admin'
        )
        self.service = Service.objects.create(
            name='Test Service', slug='test-service',
            category='development', description='A test service',
            is_active=True, order=1,
        )
        self.feature = ServiceFeature.objects.create(
            service=self.service, feature='Fast delivery', order=1,
        )
        self.client.force_login(self.user)


class ServiceModelTests(ServiceViewTestMixin, TestCase):
    def test_service_str(self):
        self.assertEqual(str(self.service), 'Test Service')

    def test_feature_str(self):
        self.assertEqual(str(self.feature), 'Test Service - Fast delivery')

    def test_service_slug_unique(self):
        with self.assertRaises(Exception):
            Service.objects.create(
                name='Duplicate', slug='test-service',
                category='design', description='Dup',
            )

    def test_feature_ordering(self):
        f2 = ServiceFeature.objects.create(service=self.service, feature='Second', order=2)
        features = list(self.service.features.all().order_by('order'))
        self.assertEqual(features[0].feature, 'Fast delivery')
        self.assertEqual(features[1].feature, 'Second')
