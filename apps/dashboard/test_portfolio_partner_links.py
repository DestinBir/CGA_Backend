from datetime import date
from io import BytesIO
from tempfile import TemporaryDirectory

from PIL import Image
from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse

from apps.clients.models import Client
from apps.projects.models import Project
from apps.website.models import Partner, PortfolioProject


class LinkWorkflowTests(TestCase):
    def setUp(self):
        self.media = TemporaryDirectory()
        self.addCleanup(self.media.cleanup)
        settings = override_settings(MEDIA_ROOT=self.media.name)
        settings.enable()
        self.addCleanup(settings.disable)
        self.user = get_user_model().objects.create_user(username='director', role='direction')
        self.client.force_login(self.user)
        self.customer = Client.objects.create(name='Acme', email='acme@example.com', phone='123', contact_person='Contact')
        self.project = Project.objects.create(
            name='Project', client=self.customer, description='Public description', budget=100,
            start_date=date(2026, 1, 1), deadline=date(2026, 12, 31),
        )

    def image(self):
        output = BytesIO()
        Image.new('RGB', (2, 2), 'white').save(output, 'PNG')
        return SimpleUploadedFile('image.png', output.getvalue(), content_type='image/png')

    def test_create_and_publish_project_draft(self):
        url = reverse('dashboard:project_portfolio_create', args=[self.project.pk])
        response = self.client.post(url, {
            'title': 'Project', 'slug': 'project', 'description': 'Reviewed description',
            'category': 'web', 'year': 2026, 'image': self.image(), 'client_name': 'Acme',
            'order': 0, 'is_active': 'on',
        })
        self.assertEqual(response.status_code, 302)
        entry = PortfolioProject.objects.get(project=self.project)
        self.assertFalse(entry.is_active)
        self.assertEqual(self.client.get(reverse('website:portfolio_detail', args=[entry.slug])).status_code, 404)
        response = self.client.post(reverse('dashboard:portfolio_update', args=[entry.pk]), {
            'title': entry.title, 'slug': entry.slug, 'description': entry.description, 'category': entry.category,
            'year': entry.year, 'client_name': entry.client_name, 'order': 0, 'publish': '1',
        })
        self.assertEqual(response.status_code, 302)
        entry.refresh_from_db()
        self.assertTrue(entry.is_active)
        self.assertEqual(self.client.get(reverse('website:portfolio_detail', args=[entry.slug])).status_code, 200)

    def test_link_existing_and_do_not_create_duplicate(self):
        entry = PortfolioProject.objects.create(title='Existing', slug='existing', category='web', description='Text', year=2026)
        url = reverse('dashboard:project_portfolio_link', args=[self.project.pk])
        self.client.post(url, {'entry': entry.pk})
        entry.refresh_from_db()
        self.assertEqual(entry.project, self.project)
        self.assertTrue(entry.is_active)
        self.client.post(url, {'entry': entry.pk})
        self.assertEqual(PortfolioProject.objects.count(), 1)

    def test_create_partner_preserves_client_and_keeps_private(self):
        response = self.client.post(reverse('dashboard:client_partner_create', args=[self.customer.pk]), {
            'name': 'Acme', 'logo': self.image(), 'order': 0, 'is_featured': 'on',
        })
        self.assertEqual(response.status_code, 302)
        partner = Partner.objects.get(client=self.customer)
        self.assertFalse(partner.is_featured)
        self.assertTrue(Client.objects.filter(pk=self.customer.pk).exists())
        self.assertTrue(Project.objects.filter(pk=self.project.pk, client=self.customer).exists())

    def test_link_existing_partner(self):
        partner = Partner.objects.create(name='Existing partner', is_featured=True)
        self.client.post(reverse('dashboard:client_partner_link', args=[self.customer.pk]), {'entry': partner.pk})
        partner.refresh_from_db()
        self.assertEqual(partner.client, self.customer)
        self.assertTrue(partner.is_featured)

    def test_permission_requires_both_roles(self):
        manager = get_user_model().objects.create_user(username='manager', role='project_manager')
        self.client.force_login(manager)
        self.client.get(reverse('dashboard:project_portfolio_create', args=[self.project.pk]))
        self.assertFalse(PortfolioProject.objects.exists())
        response = self.client.post(reverse('dashboard:project_portfolio_link', args=[self.project.pk]), {'entry': '1'})
        self.assertRedirects(response, reverse('dashboard:home'), fetch_redirect_response=False)

    def test_missing_entry_is_reported_without_server_error(self):
        response = self.client.post(reverse('dashboard:project_portfolio_link', args=[self.project.pk]), {'entry': ''})
        self.assertEqual(response.status_code, 302)
