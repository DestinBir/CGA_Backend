from datetime import date
from decimal import Decimal
from io import BytesIO

from django.contrib.auth import get_user_model
from django.template.loader import render_to_string
from django.test import TestCase
from django.urls import reverse
from pypdf import PdfReader
from weasyprint import HTML
from xhtml2pdf import pisa

from apps.clients.models import Client
from apps.finance.models import Invoice, InvoiceLineItem, Proforma, ProformaLineItem


class FinancePDFDesignTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(username='pdf-finance', role='finance')
        self.client.force_login(self.user)
        customer = Client.objects.create(
            name='Entreprise Démo', email='client@example.com', phone='123', contact_person='Contact'
        )
        self.invoice = Invoice.objects.create(
            client=customer, invoice_number='FAC-EXEMPLE', issue_date=date(2026, 1, 2),
            due_date=date(2026, 2, 2), tax_rate=Decimal('10'), notes='Note facture',
        )
        self.proforma = Proforma.objects.create(
            client=customer, proforma_number='PRO-EXEMPLE', issue_date=date(2026, 1, 2),
            expiry_date=date(2026, 2, 3), tax_rate=Decimal('10'), currency='EUR',
            description='Projet de conception', notes='Conditions proforma',
        )
        InvoiceLineItem.objects.create(invoice=self.invoice, libelle='Conseil stratégique', quantity=2, unit_price=100, discount_percent=10)
        ProformaLineItem.objects.create(proforma=self.proforma, libelle='Conseil stratégique', quantity=2, unit_price=100, discount_percent=10)

    def test_templates_preserve_information_and_legacy_amount(self):
        for kind, document, number, currency, end_date, extra in (
            ('invoice', self.invoice, 'FAC-EXEMPLE', 'USD', '02/02/2026', 'Note facture'),
            ('proforma', self.proforma, 'PRO-EXEMPLE', 'EUR', '03/02/2026', 'Conditions proforma'),
        ):
            with self.subTest(kind=kind):
                html = render_to_string(f'finance/{kind}_pdf.html', {'document': document})
                for expected in (number, 'Entreprise Démo', 'Conseil stratégique', currency,
                                 '180,00', '18,00', '198,00', '02/01/2026', end_date, extra):
                    self.assertIn(expected, html)
                self.assertIn('Détail des prestations', html)
        legacy = Invoice.objects.create(
            client=self.invoice.client, amount=Decimal('80'), issue_date=date(2026, 1, 2),
            due_date=date(2026, 2, 2),
        )
        html = render_to_string('finance/invoice_pdf.html', {'document': legacy})
        self.assertIn('Aucune ligne détaillée enregistrée.', html)
        self.assertIn('USD 80,00', html)

    def test_both_engines_render_multipage_with_all_amounts(self):
        InvoiceLineItem.objects.bulk_create([
            InvoiceLineItem(invoice=self.invoice, libelle=f'Prestation {index:02}', quantity=1, unit_price=10)
            for index in range(45)
        ])
        html = render_to_string('finance/invoice_pdf.html', {'document': self.invoice})
        output = BytesIO()
        self.assertFalse(pisa.CreatePDF(html, dest=output, encoding='utf-8').err)
        for engine, pdf in (('weasyprint', HTML(string=html).write_pdf()), ('xhtml2pdf', output.getvalue())):
            with self.subTest(engine=engine):
                reader = PdfReader(BytesIO(pdf))
                text = '\n'.join(page.extract_text() for page in reader.pages)
                self.assertGreater(len(reader.pages), 1)
                for value in ('FAC-EXEMPLE', 'Prestation 44', '630,00', '63,00', '693,00', 'Note facture'):
                    self.assertIn(value, text)
                self.assertEqual(round(float(reader.pages[0].mediabox.width)), 595)

    def test_dashboard_and_legacy_downloads_generate_valid_pdfs(self):
        for name, document in (
            ('dashboard:invoice_pdf', self.invoice), ('dashboard:proforma_pdf', self.proforma),
            ('finance:invoice_pdf', self.invoice), ('finance:proforma_pdf', self.proforma),
        ):
            with self.subTest(name=name):
                response = self.client.get(reverse(name, args=[document.pk]))
                self.assertEqual(response.status_code, 200)
                self.assertEqual(response['Content-Type'], 'application/pdf')
                self.assertTrue(response.content.startswith(b'%PDF-'))
                self.assertIn('Conseil', '\n'.join(p.extract_text() for p in PdfReader(BytesIO(response.content)).pages))
