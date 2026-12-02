from io import StringIO
from unittest.mock import patch

from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import TestCase, override_settings
from django.urls import reverse

from clients.models import Client
from core.status import InvoiceStatus
from finance.models import Invoice, Payment
from internships.models import Intern
from projects.models import Project
from services.models import Service
from website.models import Feedback, JobApplication, PortfolioProject


@override_settings(DEBUG=True)
class SeedDemoDataTests(TestCase):
    def test_seed_is_additive_repeatable_and_sends_no_notifications(self):
        client = Client.objects.bulk_create([
            Client(customer_code='EXISTING', name='Client existant', email='existing@example.invalid',
                   phone='', contact_person='Contact')
        ])[0]
        with patch('clients.models.emit_new_client_event') as client_event, \
             patch('projects.models.emit_new_project_event') as project_event, \
             patch('finance.models.emit_new_invoice_event') as invoice_event, \
             patch('website.models.NewsletterSubscription.subscribe') as subscribe:
            call_command('seed_demo_data', stdout=StringIO())
            counts = (
                Client.objects.count(), Project.objects.count(), Invoice.objects.count(), Payment.objects.count(),
                Service.objects.count(), PortfolioProject.objects.count(), Intern.objects.count(),
                JobApplication.objects.count(), Feedback.objects.count(),
            )
            call_command('seed_demo_data', stdout=StringIO())
            self.assertEqual(counts, (
                Client.objects.count(), Project.objects.count(), Invoice.objects.count(), Payment.objects.count(),
                Service.objects.count(), PortfolioProject.objects.count(), Intern.objects.count(),
                JobApplication.objects.count(), Feedback.objects.count(),
            ))
            client_event.assert_not_called()
            project_event.assert_not_called()
            invoice_event.assert_not_called()
            subscribe.assert_not_called()

        client.refresh_from_db()
        self.assertEqual(client.name, 'Client existant')
        self.assertEqual(Client.objects.filter(customer_code__startswith='DEMO-C-').count(), 16)
        self.assertEqual(PortfolioProject.objects.filter(slug__startswith='demo-projet-').count(), 12)
        self.assertEqual(Intern.objects.filter(slug__startswith='demo-stagiaire-').count(), 12)
        for invoice in Invoice.objects.filter(invoice_number__startswith='DEMO-FACT-'):
            self.assertEqual(invoice.client_id, invoice.project.client_id)
            self.assertEqual(invoice.amount, invoice.subtotal)
            paid = sum(payment.amount for payment in invoice.payments.all())
            if paid:
                self.assertEqual(invoice.status, InvoiceStatus.PAID if paid == invoice.total_amount else InvoiceStatus.PARTIALLY_PAID)

    @patch('dashboard.middleware.AutoMarkOverdueMiddleware._check_overdue_invoices')
    def test_seeded_public_entries_render_and_feedback_links_to_its_service(self, _overdue):
        call_command('seed_demo_data', stdout=StringIO())
        feedback = Feedback.objects.get(email='demo-avis-01@example.invalid')
        urls = [
            reverse('website:service_detail', args=[feedback.service.slug]),
            reverse('website:portfolio_detail', args=['demo-projet-01']),
            reverse('website:job_detail', args=['demo-emploi-01']),
            reverse('internships:detail', args=['demo-stage-01']),
            reverse('internships:intern_profile', args=['demo-stagiaire-01']),
            reverse('website:feedback_detail', args=[feedback.pk]),
        ]
        for url in urls:
            with self.subTest(url=url):
                self.assertEqual(self.client.get(url).status_code, 200)
        response = self.client.get(urls[-1])
        self.assertContains(response, f'href="{urls[0]}"')

    def test_identifier_collision_rolls_back_without_altering_existing_data(self):
        service = Service.objects.create(
            slug='demo-service-03', name='Service existant', category='development', description='Original',
        )
        with self.assertRaises(CommandError):
            call_command('seed_demo_data', stdout=StringIO())
        self.assertFalse(Service.objects.filter(slug='demo-service-01').exists())
        service.refresh_from_db()
        self.assertEqual(service.name, 'Service existant')

    @override_settings(DEBUG=False)
    def test_refuses_non_development_environment(self):
        with self.assertRaises(CommandError):
            call_command('seed_demo_data', stdout=StringIO())
