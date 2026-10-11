"""
PDF Generation Service for Invoices and Proformas
Renders the existing HTML templates to PDF via xhtml2pdf (pip-only).
"""

from django.conf import settings
from django.template.loader import render_to_string

from core.utils.pdf import html_to_pdf


class InvoicePDFGenerator:
    """Generate professional PDF invoices and proformas"""

    def __init__(self, company_name=None, company_logo=None, company_address=None, company_email=None):
        self.company_name = company_name or getattr(settings, 'DEFAULT_FROM_EMAIL', 'CGA')
        self.company_logo = company_logo or getattr(settings, 'COMPANY_LOGO_PATH', None)
        self.company_address = company_address or getattr(settings, 'COMPANY_ADDRESS', '')
        self.company_email = company_email or getattr(settings, 'INFO_EMAIL', '')

    def generate_invoice_pdf(self, invoice, filename=None):
        """Return PDF bytes for an invoice."""
        html_string = render_to_string('finance/invoice_pdf.html', {'document': invoice})
        return html_to_pdf(
            html_string,
            base_url=str(settings.BASE_DIR),
            title=f'Facture {invoice.invoice_number}',
        )

    def generate_proforma_pdf(self, proforma, filename=None):
        """Return PDF bytes for a proforma."""
        html_string = render_to_string('finance/proforma_pdf.html', {'document': proforma})
        return html_to_pdf(
            html_string,
            base_url=str(settings.BASE_DIR),
            title=f'Proforma {proforma.proforma_number}',
        )


class BulkPDFGenerator:
    """Generate multiple invoices/proformas in batch"""

    def __init__(self):
        self.generator = InvoicePDFGenerator()

    def generate_invoice_batch(self, invoices, output_dir=None):
        results = {}
        for invoice in invoices:
            try:
                pdf = self.generator.generate_invoice_pdf(invoice)
                results[invoice.id] = {
                    'success': True,
                    'pdf': pdf,
                    'filename': f'{invoice.invoice_number}.pdf',
                }
            except Exception as e:
                results[invoice.id] = {'success': False, 'error': str(e)}
        return results

    def generate_proforma_batch(self, proformas, output_dir=None):
        results = {}
        for proforma in proformas:
            try:
                pdf = self.generator.generate_proforma_pdf(proforma)
                results[proforma.id] = {
                    'success': True,
                    'pdf': pdf,
                    'filename': f'{proforma.proforma_number}.pdf',
                }
            except Exception as e:
                results[proforma.id] = {'success': False, 'error': str(e)}
        return results
