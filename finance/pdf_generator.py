"""
PDF Generation Service for Invoices and Proformas
Handles all PDF rendering logic - Web version
"""

from io import BytesIO
from datetime import datetime
from django.conf import settings
from django.template.loader import render_to_string


class InvoicePDFGenerator:
    """Generate professional PDF invoices and proformas"""
    
    def __init__(self, company_name=None, company_logo=None, company_address=None, company_email=None):
        self.company_name = company_name or getattr(settings, 'DEFAULT_FROM_EMAIL', 'CGA')
        self.company_logo = company_logo or getattr(settings, 'COMPANY_LOGO_PATH', None)
        self.company_address = company_address or getattr(settings, 'COMPANY_ADDRESS', '')
        self.company_email = company_email or getattr(settings, 'INFO_EMAIL', '')
        self.company_website = getattr(settings, 'COMPANY_WEBSITE', '')
    
    def generate_invoice_pdf(self, invoice, filename=None):
        if True:  # Always use web approach
            return self._generate_with_web(invoice, is_proforma=False)
    
    def generate_proforma_pdf(self, proforma, filename=None):
        return self._generate_with_web(proforma, is_proforma=True)
    
    def _generate_with_web(self, document, is_proforma=False):
        """Generate PDF using web-based approach (xhtml2pdf/pdfkit/WeasyPrint with fallbacks)"""
        context = self._prepare_context(document, is_proforma)
        template_name = 'finance/proforma_pdf.html' if is_proforma else 'finance/invoice_pdf.html'
        html_string = render_to_string(template_name, context)
        base_url = str(settings.BASE_DIR)

        # Try xhtml2pdf
        try:
            from xhtml2pdf import pisa
            pdf = BytesIO()
            pisa_status = pisa.CreatePDF(html_string, dest=pdf, encoding='utf-8')
            if not pisa_status.err:
                pdf.seek(0)
                return pdf
        except Exception:
            pass

        # Try pdfkit
        try:
            import pdfkit
            pdf_bytes = pdfkit.from_string(html_string, False)
            return BytesIO(pdf_bytes)
        except Exception:
            pass

        # Try WeasyPrint
        try:
            from weasyprint import HTML
            html = HTML(string=html_string, base_url=base_url)
            pdf_file = BytesIO()
            html.write_pdf(pdf_file)
            pdf_file.seek(0)
            return pdf_file
        except Exception:
            pass

        # Fallback to HTML bytes
        pdf_file = BytesIO(html_string.encode('utf-8'))
        pdf_file.seek(0)
        return pdf_file
    
    def _prepare_context(self, document, is_proforma=False):
        doc_type = 'Proforma' if is_proforma else 'Invoice'
        doc_number = document.proforma_number if is_proforma else document.invoice_number
        company_rccm = getattr(settings, 'COMPANY_RCCM', 'N/A')
        company_idnat = getattr(settings, 'COMPANY_IDNAT', 'N/A')
        company_phone = getattr(settings, 'COMPANY_PHONE', '')
        return {
            'document': document,
            'is_proforma': is_proforma,
            'doc_type': doc_type,
            'doc_number': doc_number,
            'company_name': self.company_name,
            'company_email': self.company_email,
            'company_address': self.company_address,
            'company_website': self.company_website,
            'company_rccm': company_rccm,
            'company_idnat': company_idnat,
            'company_phone': company_phone,
            'generated_date': datetime.now().strftime('%d/%m/%Y'),
            'currency': getattr(document, 'currency', 'USD'),
            'status': getattr(document, 'status', 'DRAFT'),
            'created_by': getattr(document, 'created_by', 'N/A'),
        }


class BulkPDFGenerator:
    """Bulk PDF generation for multiple documents"""
    def __init__(self):
        self.invoice_generator = InvoicePDFGenerator()

    def generate_invoices_pdf(self, invoices, output_dir=None):
        """Generate PDFs for multiple invoices"""
        results = []
        for invoice in invoices:
            try:
                pdf = self.invoice_generator.generate_invoice_pdf(invoice)
                results.append({
                    'invoice': invoice,
                    'pdf': pdf,
                    'success': True
                })
            except Exception as e:
                results.append({
                    'invoice': invoice,
                    'error': str(e),
                    'success': False
                })
        return results

    def generate_proformas_pdf(self, proformas, output_dir=None):
        """Generate PDFs for multiple proformas"""
        results = []
        for proforma in proformas:
            try:
                pdf = self.invoice_generator.generate_proforma_pdf(proforma)
                results.append({
                    'proforma': proforma,
                    'pdf': pdf,
                    'success': True
                })
            except Exception as e:
                results.append({
                    'proforma': proforma,
                    'error': str(e),
                    'success': False
                })
        return results
