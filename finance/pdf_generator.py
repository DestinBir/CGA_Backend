"""
PDF Generation Service for Invoices and Proformas
Handles all PDF rendering logic
"""

from io import BytesIO
from datetime import datetime, timedelta
from decimal import ROUND_HALF_UP
from django.conf import settings
from django.utils.translation import gettext as _
from django.template.loader import render_to_string

try:
    from weasyprint import HTML
    WEASYPRINT_AVAILABLE = True
except ImportError:
    WEASYPRINT_AVAILABLE = False

try:
    from reportlab.lib.pagesizes import letter, A4
    from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
    from reportlab.lib.units import inch
    from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer, PageBreak
    from reportlab.lib import colors
    REPORTLAB_AVAILABLE = True
except ImportError:
    REPORTLAB_AVAILABLE = False


class InvoicePDFGenerator:
    """Generate professional PDF invoices and proformas"""
    
    PAPER_SIZE = A4 if REPORTLAB_AVAILABLE else None
    MARGIN = 0.5 * inch if REPORTLAB_AVAILABLE else None
    
    def __init__(self, company_name=None, company_logo=None, company_address=None, company_email=None):
        """
        Initialize PDF generator with company details
        
        Args:
            company_name: Company name (e.g., 'Code Growth Alive')
            company_logo: Path to company logo image
            company_address: Company address
            company_email: Company email for contact
        """
        self.company_name = company_name or getattr(settings, 'DEFAULT_FROM_EMAIL', 'CGA')
        self.company_logo = company_logo or getattr(settings, 'COMPANY_LOGO_PATH', None)
        self.company_address = company_address or getattr(settings, 'COMPANY_ADDRESS', '')
        self.company_email = company_email or getattr(settings, 'INFO_EMAIL', '')
        self.company_website = getattr(settings, 'COMPANY_WEBSITE', '')
    
    def generate_invoice_pdf(self, invoice, filename=None):
        """
        Generate PDF for an invoice
        
        Args:
            invoice: Invoice model instance
            filename: Optional output filename
            
        Returns:
            BytesIO object containing PDF data
        """
        if WEASYPRINT_AVAILABLE:
            return self._generate_with_weasyprint(invoice, is_proforma=False)
        elif REPORTLAB_AVAILABLE:
            return self._generate_with_reportlab(invoice, is_proforma=False)
        else:
            raise ImportError('Either weasyprint or reportlab must be installed')
    
    def generate_proforma_pdf(self, proforma, filename=None):
        """
        Generate PDF for a proforma invoice
        
        Args:
            proforma: Proforma model instance
            filename: Optional output filename
            
        Returns:
            BytesIO object containing PDF data
        """
        if WEASYPRINT_AVAILABLE:
            return self._generate_with_weasyprint(proforma, is_proforma=True)
        elif REPORTLAB_AVAILABLE:
            return self._generate_with_reportlab(proforma, is_proforma=True)
        else:
            raise ImportError('Either weasyprint or reportlab must be installed')
    
    def _generate_with_weasyprint(self, document, is_proforma=False):
        """Generate PDF using WeasyPrint (HTML-based, more flexible)"""
        context = self._prepare_context(document, is_proforma)
        template_name = 'finance/proforma_pdf.html' if is_proforma else 'finance/invoice_pdf.html'
        
        html_string = render_to_string(template_name, context)
        
        # Create HTML object with A4 page size and proper margins
        # Convert BASE_DIR to string to avoid PosixPath error
        base_url = str(settings.BASE_DIR)
        html = HTML(string=html_string, base_url=base_url)
        
        # Generate PDF with A4 specifications
        pdf_file = BytesIO()
        # The CSS is already embedded in the HTML template via <style> tags
        html.write_pdf(pdf_file)
        pdf_file.seek(0)
        
        return pdf_file
    
    def _get_pdf_css(self):
        """Get additional CSS for PDF generation to ensure A4 compliance"""
        return """
        @page {
            size: A4;
            margin: 0;
        }
        
        @page {
            margin-top: 0;
            margin-bottom: 0;
            margin-left: 0;
            margin-right: 0;
        }
        
        * {
            margin: 0;
            padding: 0;
            box-sizing: border-box;
        }
        
        html, body {
            width: 210mm;
            height: 297mm;
            margin: 0;
            padding: 0;
        }
        
        .page {
            width: 210mm;
            height: 297mm;
            page-break-after: always;
        }
        
        /* Ensure no page breaks in middle of content */
        table { page-break-inside: avoid; }
        .signature-section { page-break-inside: avoid; }
        """
    
    def _generate_with_reportlab(self, document, is_proforma=False):
        """Generate PDF using ReportLab (programmatic, lower-level control)"""
        buffer = BytesIO()
        doc = SimpleDocTemplate(
            buffer,
            pagesize=self.PAPER_SIZE,
            rightMargin=self.MARGIN,
            leftMargin=self.MARGIN,
            topMargin=self.MARGIN,
            bottomMargin=self.MARGIN,
        )
        
        # Build PDF elements
        elements = self._build_pdf_elements(document, is_proforma)
        
        # Build PDF
        doc.build(elements)
        buffer.seek(0)
        
        return buffer
    
    def _prepare_context(self, document, is_proforma=False):
        """Prepare context data for PDF templates"""
        doc_type = 'Proforma' if is_proforma else 'Invoice'
        doc_number = document.proforma_number if is_proforma else document.invoice_number
        
        # Get company details from settings or use defaults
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
    
    def _build_pdf_elements(self, document, is_proforma=False):
        """Build ReportLab PDF elements (fallback if WeasyPrint not available)"""
        styles = getSampleStyleSheet()
        elements = []
        
        # Header
        doc_type = 'PROFORMA' if is_proforma else 'INVOICE'
        doc_number = document.proforma_number if is_proforma else document.invoice_number
        
        title_style = ParagraphStyle(
            'CustomTitle',
            parent=styles['Heading1'],
            fontSize=24,
            textColor=colors.HexColor('#1F2937'),
            spaceAfter=6,
            alignment=1,  # Center
        )
        
        elements.append(Paragraph(f'{doc_type} {doc_number}', title_style))
        elements.append(Spacer(1, 0.3 * inch))
        
        # Company and client info
        info_data = [
            [
                Paragraph('<b>FROM:</b><br/>' + self.company_name, styles['Normal']),
                Paragraph('<b>TO:</b><br/>' + document.client.name, styles['Normal']),
            ]
        ]
        info_table = Table(info_data, colWidths=[3 * inch, 3 * inch])
        info_table.setStyle(TableStyle([
            ('VALIGN', (0, 0), (-1, -1), 'TOP'),
            ('LEFTPADDING', (0, 0), (-1, -1), 0),
            ('RIGHTPADDING', (0, 0), (-1, -1), 0),
        ]))
        elements.append(info_table)
        elements.append(Spacer(1, 0.3 * inch))
        
        # Invoice details
        issue_date = document.issue_date if hasattr(document, 'issue_date') else datetime.now().date()
        expiry_or_due = document.expiry_date if is_proforma else document.due_date if hasattr(document, 'due_date') else None
        
        details_data = [
            ['Issue Date:', issue_date.strftime('%d/%m/%Y')],
            [('Expiry' if is_proforma else 'Due') + ' Date:', expiry_or_due.strftime('%d/%m/%Y') if expiry_or_due else 'N/A'],
        ]
        details_table = Table(details_data, colWidths=[2 * inch, 2 * inch])
        details_table.setStyle(TableStyle([
            ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
        ]))
        elements.append(details_table)
        elements.append(Spacer(1, 0.3 * inch))
        
        # Line items / Amount details
        currency = document.currency if hasattr(document, 'currency') else 'USD'
        
        line_data = [
            ['Description', 'Amount', 'Tax Rate', 'Tax', 'Total'],
            [
                'Service/Product',
                f'{document.amount:.2f} {currency}',
                f'{document.tax_rate:.0f}%',
                f'{document.tax_amount:.2f} {currency}',
                f'{document.total_amount:.2f} {currency}',
            ]
        ]
        
        line_table = Table(line_data, colWidths=[2.5 * inch, 1.2 * inch, 1 * inch, 1 * inch, 1.3 * inch])
        line_table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#E5E7EB')),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.black),
            ('ALIGN', (0, 0), (-1, -1), 'RIGHT'),
            ('ALIGN', (0, 0), (0, -1), 'LEFT'),
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 0), (-1, 0), 12),
            ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
            ('GRID', (0, 0), (-1, -1), 1, colors.black),
        ]))
        elements.append(line_table)
        elements.append(Spacer(1, 0.3 * inch))
        
        # Notes
        if document.notes:
            notes_title = Paragraph('<b>Notes:</b>', styles['Normal'])
            notes_content = Paragraph(document.notes, styles['Normal'])
            elements.append(notes_title)
            elements.append(notes_content)
        
        return elements


class BulkPDFGenerator:
    """Generate multiple invoices/proformas in batch"""
    
    def __init__(self):
        self.generator = InvoicePDFGenerator()
    
    def generate_invoice_batch(self, invoices, output_dir=None):
        """
        Generate PDFs for multiple invoices
        
        Args:
            invoices: QuerySet or list of Invoice instances
            output_dir: Optional directory to save PDFs
            
        Returns:
            Dictionary mapping invoice IDs to PDF BytesIO objects or file paths
        """
        results = {}
        
        for invoice in invoices:
            try:
                pdf = self.generator.generate_invoice_pdf(invoice)
                results[invoice.id] = {
                    'success': True,
                    'pdf': pdf,
                    'filename': f'{invoice.invoice_number}.pdf'
                }
            except Exception as e:
                results[invoice.id] = {
                    'success': False,
                    'error': str(e)
                }
        
        return results
    
    def generate_proforma_batch(self, proformas, output_dir=None):
        """
        Generate PDFs for multiple proformas
        
        Args:
            proformas: QuerySet or list of Proforma instances
            output_dir: Optional directory to save PDFs
            
        Returns:
            Dictionary mapping proforma IDs to PDF BytesIO objects or file paths
        """
        results = {}
        
        for proforma in proformas:
            try:
                pdf = self.generator.generate_proforma_pdf(proforma)
                results[proforma.id] = {
                    'success': True,
                    'pdf': pdf,
                    'filename': f'{proforma.proforma_number}.pdf'
                }
            except Exception as e:
                results[proforma.id] = {
                    'success': False,
                    'error': str(e)
                }
        
        return results
