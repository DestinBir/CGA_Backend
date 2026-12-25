from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from apps.clients.models import Client

User = get_user_model()


class ClientViewTestMixin:
    def setUp(self):
        self.user = User.objects.create_user(
            username='testuser', password='pass12345', role='admin'
        )
        self.client_obj = Client.objects.create(
            name='Test Client', email='test@client.com', phone='+243000',
            contact_person='John Doe', created_by=self.user, status='active',
        )
        self.client.force_login(self.user)


class ClientListViewTests(ClientViewTestMixin, TestCase):
    def test_list_requires_login(self):
        self.client.logout()
        response = self.client.get(reverse('clients:list'))
        self.assertEqual(response.status_code, 302)

    def test_list_returns_200(self):
        response = self.client.get(reverse('clients:list'))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Test Client')

    def test_search_filter(self):
        response = self.client.get(reverse('clients:list') + '?search=Test')
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Test Client')

    def test_status_filter(self):
        response = self.client.get(reverse('clients:list') + '?status=active')
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Test Client')


class ClientDetailViewTests(ClientViewTestMixin, TestCase):
    def test_detail_returns_200(self):
        response = self.client.get(reverse('clients:detail', kwargs={'pk': self.client_obj.pk}))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Test Client')
        self.assertContains(response, 'test@client.com')


class ClientCreateViewTests(ClientViewTestMixin, TestCase):
    def test_create_returns_form(self):
        response = self.client.get(reverse('clients:create'))
        self.assertEqual(response.status_code, 200)

    def test_create_post(self):
        response = self.client.post(reverse('clients:create'), {
            'name': 'New Client',
            'email': 'new@client.com',
            'phone': '+243111',
            'contact_person': 'Jane Doe',
            'client_type': 'company',
            'industry': 'technology',
            'source': 'website',
            'city': 'Bukavu',
            'country': 'RDC',
            'status': 'prospect',
        })
        self.assertEqual(response.status_code, 302)
        self.assertTrue(Client.objects.filter(email='new@client.com').exists())


class ClientUpdateViewTests(ClientViewTestMixin, TestCase):
    def test_update_returns_form(self):
        response = self.client.get(reverse('clients:edit', kwargs={'pk': self.client_obj.pk}))
        self.assertEqual(response.status_code, 200)

    def test_update_post(self):
        response = self.client.post(reverse('clients:edit', kwargs={'pk': self.client_obj.pk}), {
            'name': 'Updated Client',
            'email': 'updated@client.com',
            'phone': '+243222',
            'contact_person': 'Updated Person',
            'client_type': 'company',
            'industry': 'technology',
            'source': 'direct',
            'city': 'Bukavu',
            'country': 'RDC',
            'status': 'active',
        })
        self.assertEqual(response.status_code, 302)
        self.client_obj.refresh_from_db()
        self.assertEqual(self.client_obj.name, 'Updated Client')


class ClientDeleteViewTests(ClientViewTestMixin, TestCase):
    def test_delete_post(self):
        response = self.client.post(reverse('clients:delete', kwargs={'pk': self.client_obj.pk}))
        self.assertEqual(response.status_code, 302)
        self.assertFalse(Client.objects.filter(pk=self.client_obj.pk).exists())
