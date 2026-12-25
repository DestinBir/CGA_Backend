from datetime import date
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from apps.clients.models import Client
from apps.finance.forms import InvoiceForm, ProformaForm
from apps.finance.models import Invoice, InvoiceLineItem, Proforma, ProformaLineItem
from apps.projects.models import Project


class DocumentProjectLinkTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(username='director', role='direction')
        self.client.force_login(self.user)
        self.customer = Client.objects.create(
            name='Customer', email='customer@example.com', phone='123', contact_person='Contact',
        )
        self.project = Project.objects.create(
            name='Project', client=self.customer, description='Description', budget=100,
            start_date=date(2026, 1, 1), deadline=date(2026, 12, 31),
        )

    def test_create_and_update_preserve_project_client_and_tax_rate(self):
        cases = (
            ('invoice', Invoice, InvoiceLineItem, InvoiceForm, 'due_date'),
            ('proforma', Proforma, ProformaLineItem, ProformaForm, 'expiry_date'),
        )
        for kind, model, line_model, form_class, date_field in cases:
            with self.subTest(kind=kind):
                payload = {
                    'client': self.customer.pk, 'project': self.project.pk, 'tax_rate': '16.00',
                    date_field: timezone.localdate().isoformat(),
                    'lines-TOTAL_FORMS': '1', 'lines-INITIAL_FORMS': '0',
                    'lines-MIN_NUM_FORMS': '1', 'lines-MAX_NUM_FORMS': '1000',
                    'lines-0-libelle': 'Service', 'lines-0-quantity': '1',
                    'lines-0-unit_price': '100', 'lines-0-discount_percent': '0', 'lines-0-order': '0',
                }
                response = self.client.post(reverse(f'dashboard:{kind}_create'), payload)
                self.assertEqual(response.status_code, 302, getattr(response, 'context', None))
                document = model.objects.get(client=self.customer)
                self.assertEqual(document.project, self.project)
                self.assertEqual(document.tax_rate, Decimal('16'))
                form = form_class(instance=document)
                self.assertEqual(form['client'].value(), self.customer.pk)
                self.assertEqual(form['project'].value(), self.project.pk)
                self.assertEqual(str(form['tax_rate']).count('value='), 1)

                line = line_model.objects.get(**{kind: document})
                payload.update({
                    'lines-INITIAL_FORMS': '1', 'lines-0-id': line.pk,
                    'notes': 'Edited',
                })
                response = self.client.post(reverse(f'dashboard:{kind}_update', args=[document.pk]), payload)
                self.assertEqual(response.status_code, 302, getattr(response, 'context', None))
                document.refresh_from_db()
                self.assertEqual(document.project, self.project)
                self.assertEqual(document.client, self.customer)
                self.assertEqual(document.tax_rate, Decimal('16'))
                self.assertEqual(document.notes, 'Edited')

                payload['lines-0-unit_price'] = '125'
                response = self.client.post(reverse(f'finance:{kind}_edit', args=[document.pk]), payload)
                self.assertEqual(response.status_code, 302, getattr(response, 'context', None))
                document.refresh_from_db()
                self.assertEqual(document.project, self.project)
                self.assertEqual(document.amount, Decimal('125'))
