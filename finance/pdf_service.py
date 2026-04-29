"""
PDF Generation Service for Invoice and Proforma
Generates professional PDFs using WeasyPrint
"""

from django.template.loader import render_to_string
from django.conf import settings
from weasyprint import HTML


class InvoicePDFGenerator:
    """Generates professional invoice PDFs"""
    
    @staticmethod
    def generate_invoice_pdf(invoice, request=None):
        """
        Generate a professional PDF for an invoice
        Returns PDF bytes
        """
        html_string = render_to_string('finance/invoice_pdf.html', {'document': invoice})
        
        # Generate PDF
        html = HTML(string=html_string, base_url=str(settings.BASE_DIR) if request is None else request.build_absolute_uri('/'))
        pdf_bytes = html.write_pdf()
        
        return pdf_bytes
    
    @staticmethod
    def get_invoice_pdf_filename(invoice):
        """Get the filename for invoice PDF"""
        return f"facture-{invoice.invoice_number}.pdf"


class ProformaPDFGenerator:
    """Generates professional proforma PDFs"""
    
    @staticmethod
    def generate_proforma_pdf(proforma, request=None):
        """
        Generate a professional PDF for a proforma
        Returns PDF bytes
        """
        html_string = render_to_string('finance/proforma_pdf.html', {'document': proforma})
        
        # Generate PDF
        html = HTML(string=html_string, base_url=str(settings.BASE_DIR) if request is None else request.build_absolute_uri('/'))
        pdf_bytes = html.write_pdf()
        
        return pdf_bytes
    
    @staticmethod
    def get_proforma_pdf_filename(proforma):
        """Get the filename for proforma PDF"""
        return f"proforma-{proforma.proforma_number}.pdf"
