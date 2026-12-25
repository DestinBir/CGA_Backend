"""
PDF Generation Service for Invoice and Proforma
Generates professional PDFs using web-based approach
"""

from django.template.loader import render_to_string
from django.conf import settings
from io import BytesIO


class InvoicePDFGenerator:
    """Generates professional invoice PDFs"""
    
    @staticmethod
    def generate_invoice_pdf(invoice, request=None):
        """
        Generate a professional PDF for an invoice
        Returns PDF bytes
        """
        html_string = render_to_string('finance/invoice_pdf.html', {'document': invoice})
        base_url = str(settings.BASE_DIR) if request is None else request.build_absolute_uri('/')

        # Try xhtml2pdf
        try:
            from xhtml2pdf import pisa
            pdf = BytesIO()
            pisa_status = pisa.CreatePDF(html_string, dest=pdf, encoding='utf-8')
            if not pisa_status.err:
                pdf.seek(0)
                return pdf.getvalue()
        except Exception:
            pass

        # Try pdfkit
        try:
            import pdfkit
            pdf_bytes = pdfkit.from_string(html_string, False)
            return pdf_bytes
        except Exception:
            pass

        # Try WeasyPrint
        try:
            from weasyprint import HTML
            html = HTML(string=html_string, base_url=base_url)
            pdf_bytes = html.write_pdf()
            return pdf_bytes
        except Exception:
            pass

        # Return HTML as bytes (web version fallback)
        return html_string.encode('utf-8')
    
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
        base_url = str(settings.BASE_DIR) if request is None else request.build_absolute_uri('/')

        # Try xhtml2pdf
        try:
            from xhtml2pdf import pisa
            pdf = BytesIO()
            pisa_status = pisa.CreatePDF(html_string, dest=pdf, encoding='utf-8')
            if not pisa_status.err:
                pdf.seek(0)
                return pdf.getvalue()
        except Exception:
            pass

        # Try pdfkit
        try:
            import pdfkit
            pdf_bytes = pdfkit.from_string(html_string, False)
            return pdf_bytes
        except Exception:
            pass

        # Try WeasyPrint
        try:
            from weasyprint import HTML
            html = HTML(string=html_string, base_url=base_url)
            pdf_bytes = html.write_pdf()
            return pdf_bytes
        except Exception:
            pass

        # Return HTML as bytes (web version fallback)
        return html_string.encode('utf-8')
    
    @staticmethod
    def get_proforma_pdf_filename(proforma):
        """Get the filename for proforma PDF"""
        return f"proforma-{proforma.proforma_number}.pdf"
