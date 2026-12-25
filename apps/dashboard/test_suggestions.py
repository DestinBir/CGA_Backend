import re
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core import signing
from django.test import Client as HttpClient, TestCase
from django.urls import reverse

from apps.clients.models import Client
from apps.dashboard.models import Conversation
from apps.dashboard.suggestions import TOKEN_SALT


@patch('apps.dashboard.middleware.AutoMarkOverdueMiddleware._check_overdue_invoices')
class FieldSuggestionsTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(username='crm', role='marketing')
        self.client.force_login(self.user)
        Client.objects.create(name='Acme Alpha', email='alpha@example.com', phone='123', contact_person='Contact')
        Client.objects.create(name='Acme Beta', email='beta@example.com', phone='456', contact_person='Contact')

    def token_from_form(self, response, field_id):
        content = response.content.decode()
        match = re.search(r'<(?:input|textarea)\b[^>]*\bid="' + field_id + r'"[^>]*>', content)
        self.assertIsNotNone(match)
        token = re.search(r'data-suggestion-token="([^"]+)"', match.group())
        self.assertIsNotNone(token)
        return token.group(1)

    def test_existing_values_are_suggested_on_client_form(self, _overdue):
        response = self.client.get(reverse('dashboard:client_create'))
        self.assertEqual(response.status_code, 200)
        token = self.token_from_form(response, 'id_name')
        url = reverse('dashboard:field_suggestions')
        result = self.client.post(url, {'token': token, 'q': 'acme'})
        self.assertEqual(result.status_code, 200)
        self.assertEqual(result.json()['suggestions'], ['Acme Alpha', 'Acme Beta'])
        self.assertIn('no-store', result['Cache-Control'])
        self.assertEqual(self.client.post(url, {'token': token, 'q': 'a'}).json()['suggestions'], [])

    def test_permissions_are_rechecked_and_tokens_are_user_bound(self, _overdue):
        token = self.token_from_form(self.client.get(reverse('dashboard:client_create')), 'id_name')
        url = reverse('dashboard:field_suggestions')
        self.user.role = 'employee'
        self.user.save(update_fields=['role'])
        self.assertEqual(self.client.post(url, {'token': token, 'q': 'acme'}).status_code, 403)
        other = get_user_model().objects.create_user(username='other', role='marketing')
        self.client.force_login(other)
        self.assertEqual(self.client.post(url, {'token': token, 'q': 'acme'}).status_code, 400)
        self.assertEqual(self.client.post(url, {'token': token + 'x', 'q': 'acme'}).status_code, 400)
        self.client.logout()
        self.assertEqual(self.client.post(url, {'token': token, 'q': 'acme'}).status_code, 401)

    def test_private_conversation_suggestions_are_scoped_to_participants(self, _overdue):
        other = get_user_model().objects.create_user(username='recipient', role='employee')
        visible = Conversation.objects.create(subject='Projet visible')
        visible.participants.add(self.user)
        hidden = Conversation.objects.create(subject='Projet confidentiel')
        hidden.participants.add(other)
        token = self.token_from_form(self.client.get(reverse('dashboard:conversation_create')), 'id_subject')
        response = self.client.post(reverse('dashboard:field_suggestions'), {'token': token, 'q': 'Projet'})
        self.assertEqual(response.json()['suggestions'], ['Projet visible'])

    def test_sensitive_and_unrecognised_fields_are_never_suggested(self, _overdue):
        admin = get_user_model().objects.create_user(username='admin-test', role='admin')
        self.client.force_login(admin)
        response = self.client.get(reverse('dashboard:user_create'))
        self.assertNotRegex(response.content.decode(), r'<input[^>]*type="password"[^>]*data-suggestion-token')
        for field in ('password', 'not_a_field'):
            token = signing.dumps({'user': admin.pk, 'model': 'accounts.user', 'field': field}, salt=TOKEN_SALT)
            result = self.client.post(reverse('dashboard:field_suggestions'), {'token': token, 'q': 'xx'})
            self.assertEqual(result.status_code, 400)

    def test_suggestions_require_csrf_and_limit_results(self, _overdue):
        for index in range(15):
            Client.objects.create(name=f'Acme {index:02}', email=f'test{index}@example.com', phone='1', contact_person='Contact')
        token = self.token_from_form(self.client.get(reverse('dashboard:client_create')), 'id_name')
        url = reverse('dashboard:field_suggestions')
        self.assertEqual(len(self.client.post(url, {'token': token, 'q': 'Acme'}).json()['suggestions']), 10)
        csrf_client = HttpClient(enforce_csrf_checks=True)
        csrf_client.force_login(self.user)
        self.assertEqual(csrf_client.post(url, {'token': token, 'q': 'Acme'}).status_code, 403)
        self.assertEqual(self.client.post(url, {'token': token, 'q': 'x' * 201}).status_code, 400)

    def test_invoice_line_forms_and_dynamic_template_include_suggestions(self, _overdue):
        self.user.role = 'finance'
        self.user.save(update_fields=['role'])
        response = self.client.get(reverse('dashboard:invoice_create'))
        self.assertEqual(response.status_code, 200)
        self.token_from_form(response, 'id_lines-0-libelle')
        self.token_from_form(response, 'id_lines-__prefix__-libelle')
        token = self.token_from_form(response, 'id_client_name')
        suggestions = self.client.post(reverse('dashboard:field_suggestions'), {'token': token, 'q': 'acme'})
        self.assertEqual(suggestions.json()['suggestions'], ['Acme Alpha', 'Acme Beta'])
