import json
from datetime import timedelta
from unittest import mock

from django.core.cache import cache
from django.test import override_settings
from django.urls import reverse
from django.utils import timezone

from apps.integrations import http, services
from apps.integrations.models import ApiClient, ApiKey, ApiRequestLog, WebhookDelivery, WebhookEndpoint
from apps.products.models import Product
from apps.subscriptions.models import Customer, Plan, Subscription, UsageRecord
from apps.core.utils.crypto import decrypt_secret

from .base import ErpTestCase


class ApiTests(ErpTestCase):
    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        cls.atlas = Product.objects.create(name='ATLAS', slug='atlas', legal_entity='separate', entity_name='X')
        cls.kansi = Product.objects.create(name='KANSI', slug='kansi', legal_entity='separate', entity_name='Y')
        cls.caller = ApiClient.objects.create(name='Atlas app', product=cls.atlas, scopes=['products:read', 'customers:read', 'customers:write', 'usage:write'])
        cls.key, cls.raw = ApiKey.issue(cls.caller, 'prod', cls.admin)

    def setUp(self):
        cache.clear()

    def call(self, name, *args, raw=None, data=None, method='get', **kwargs):
        headers = {'Authorization': f'Api-Key {raw or self.raw}'}
        if data is not None:
            return getattr(self.client, 'post' if method == 'get' else method)(reverse(f'api:{name}', args=args), json.dumps(data), content_type='application/json', headers=headers)
        return self.client.get(reverse(f'api:{name}', args=args), headers=headers, **kwargs)

    def test_key_is_hashed_and_required(self):
        self.assertNotIn(self.raw, str(ApiKey.objects.values().get()))
        self.assertEqual(self.client.get(reverse('api:products')).status_code, 401)
        self.assertEqual(self.call('products', raw=self.raw[:-1] + 'x').status_code, 401)
        self.client.force_login(self.admin)      # a browser session is not an API credential
        self.assertEqual(self.client.get(reverse('api:products')).status_code, 401)

    def test_revoked_expired_and_inactive_are_refused(self):
        for change in ({'revoked_at': timezone.now()}, {'revoked_at': None, 'expires_at': timezone.now() - timedelta(1)}):
            ApiKey.objects.filter(pk=self.key.pk).update(**change)
            self.assertEqual(self.call('products').status_code, 401)
        ApiKey.objects.filter(pk=self.key.pk).update(expires_at=None)
        ApiClient.objects.update(is_active=False)
        self.assertEqual(self.call('products').status_code, 401)

    def test_scope_and_product_isolation(self):
        Customer.objects.create(product=self.kansi, name='Secret')
        self.assertEqual([p['slug'] for p in self.call('products').json()['results']], ['atlas'])
        self.assertEqual(self.call('customers').json()['count'], 0)
        self.assertEqual(self.call('subscriptions').status_code, 403)
        created = self.call('customers', data={'name': 'École', 'product': self.kansi.pk})
        self.assertEqual(created.status_code, 201, created.content)
        self.assertEqual(Customer.objects.get(name='École').product, self.atlas)
        customer = Customer.objects.get(name='Secret')
        plan = Plan.objects.create(product=self.kansi, name='U', billing_model='usage', unit_label='x', price=1)
        foreign = Subscription.objects.create(customer=customer, plan=plan)
        self.assertEqual(self.call('usage', data={'subscription': foreign.pk, 'quantity': 5}).status_code, 400)
        self.assertFalse(UsageRecord.objects.exists())

    def test_rate_limit_and_log(self):
        ApiClient.objects.update(rate_limit=2)
        self.assertEqual([self.call('products').status_code for _ in range(3)], [200, 200, 429])
        self.assertEqual(ApiRequestLog.objects.filter(client=self.caller).count(), 3)
        self.assertNotIn(self.raw, str(list(ApiRequestLog.objects.values())))

    def test_guessing_keys_is_slowed_down(self):
        for _ in range(20):
            self.call('products', raw='cga_wrong')
        self.assertEqual(self.call('products').status_code, 401)

    def test_documentation_is_for_authorised_staff(self):
        self.assertEqual(self.client.get(reverse('api:schema')).status_code, 302)
        self.login(self.staff)
        self.assertEqual(self.client.get(reverse('api:docs')).status_code, 403)
        self.login(self.admin)
        self.assertContains(self.client.get(reverse('api:schema')), '/api/v1/customers/')
        self.assertEqual(self.client.get(reverse('api:docs')).status_code, 200)

    def test_new_key_is_shown_once(self):
        self.login(self.admin)
        page = self.act('api_management', 'clients', self.caller, 'new-key', label='second', expires_at='')
        self.assertContains(page, 'cga_')
        self.assertEqual(page['Cache-Control'], 'no-store')
        self.assertNotContains(self.client.get(self.url('api_management', 'clients', 'detail', self.caller.pk)), page.context['value'])


class WebhookTests(ErpTestCase):
    def endpoint(self):
        endpoint = WebhookEndpoint.objects.create(name='W', url='https://hooks.example.com/x', events=['lead.created'])
        services.new_secret(endpoint, self.admin)
        return endpoint

    def test_signed_delivery_and_retry(self):
        from apps.crm.models import Lead
        endpoint = self.endpoint()
        with mock.patch.object(http, 'request', return_value=(503, b'')) as sent, self.captureOnCommitCallbacks(execute=True):
            Lead.objects.create(name='X', email='x@example.test')
        delivery = WebhookDelivery.objects.get()
        self.assertEqual((delivery.status, delivery.attempts), ('retrying', 1))
        self.assertNotIn('x@example.test', json.dumps(delivery.payload))
        headers, body = sent.call_args.kwargs['headers'], sent.call_args.kwargs['body']
        stamp, signature = headers['X-CGA-Signature'].split(',')
        self.assertEqual(signature, 'v1=' + services.sign(decrypt_secret(bytes(endpoint.encrypted_secret)), stamp[2:], body))
        WebhookDelivery.objects.update(next_attempt_at=timezone.now())
        with mock.patch.object(http, 'request', return_value=(200, b'')):
            services.deliver_due()
            services.deliver_due()
        delivery.refresh_from_db()
        self.assertEqual((delivery.status, delivery.attempts), ('delivered', 2))

    def test_internal_addresses_are_refused(self):
        for address in ('127.0.0.1', '10.0.0.5', '169.254.169.254', '::1', '::ffff:192.168.1.1'):
            with self.subTest(address), mock.patch('socket.getaddrinfo', return_value=[(0, 0, 0, '', (address, 443))]):
                with self.assertRaises(http.UnsafeAddress):
                    http.request('POST', 'https://hooks.example.com/x')


class ClientAddressTests(ErpTestCase):
    def test_forwarded_header_counts_only_behind_a_known_proxy(self):
        from django.test import RequestFactory

        from apps.core.utils.ip import client_ip
        request = RequestFactory().get('/', REMOTE_ADDR='10.0.0.1', HTTP_X_FORWARDED_FOR='6.6.6.6, 41.0.0.9')
        self.assertEqual(client_ip(request), '10.0.0.1')
        with override_settings(TRUSTED_PROXY_COUNT=1):
            self.assertEqual(client_ip(request), '41.0.0.9')
