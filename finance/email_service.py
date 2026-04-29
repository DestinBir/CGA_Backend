"""
Email Service for Invoice and Proforma
Handles sending documents to clients
"""

from django.core.mail import EmailMessage
from django.template.loader import render_to_string
from django.conf import settings
from django.utils import timezone
from datetime import datetime


class InvoiceEmailService:
    """Service for sending invoice emails"""
    
    @staticmethod
    def send_invoice_email(invoice, recipient_email=None, message_text=""):
        """
        Send invoice to client via email with PDF attachment
        """
        if not recipient_email:
            recipient_email = invoice.client.email
        
        if not recipient_email:
            return False, "Client email not found"
        
        try:
            # Prepare context
            context = {
                'invoice': invoice,
                'client': invoice.client,
                'company': {
                    'name': 'Code Growth Alive',
                    'address': 'Kinshasa, Democratic Republic of Congo',
                    'email': settings.INFO_EMAIL,
                    'website': 'www.codegrowthalive.com',
                }
            }
            
            # Render email body
            html_message = render_to_string('emails/invoice_email.html', context)
            subject = f'Facture {invoice.invoice_number} - Code Growth Alive'
            
            # Create email
            email = EmailMessage(
                subject=subject,
                body=html_message,
                from_email=settings.INFO_EMAIL,
                to=[recipient_email],
            )
            email.content_subtype = 'html'
            
            # Try to attach PDF
            try:
                from weasyprint import HTML
                html_string = render_to_string('finance/invoice_pdf.html', {'document': invoice})
                pdf = HTML(string=html_string, base_url=str(settings.BASE_DIR))
                pdf_bytes = pdf.write_pdf()
                email.attach(
                    f'facture-{invoice.invoice_number}.pdf',
                    pdf_bytes,
                    'application/pdf'
                )
            except ImportError:
                pass  # Continue without PDF if WeasyPrint is not available
            
            # Send email
            email.send()
            
            # Update sent date
            invoice.sent_date = timezone.now()
            invoice.save()
            
            return True, "Email sent successfully"
            
        except Exception as e:
            return False, f"Error sending email: {str(e)}"


class ProformaEmailService:
    """Service for sending proforma emails"""
    
    @staticmethod
    def send_proforma_email(proforma, recipient_email=None, message_text=""):
        """
        Send proforma to client via email with PDF attachment
        """
        if not recipient_email:
            recipient_email = proforma.client.email
        
        if not recipient_email:
            return False, "Client email not found"
        
        try:
            # Prepare context
            context = {
                'proforma': proforma,
                'client': proforma.client,
                'company': {
                    'name': 'Code Growth Alive',
                    'address': 'Kinshasa, Democratic Republic of Congo',
                    'email': settings.INFO_EMAIL,
                    'website': 'www.codegrowthalive.com',
                }
            }
            
            # Render email body
            html_message = render_to_string('emails/proforma_email.html', context)
            subject = f'Devis Pro-forma {proforma.proforma_number} - Code Growth Alive'
            
            # Create email
            email = EmailMessage(
                subject=subject,
                body=html_message,
                from_email=settings.INFO_EMAIL,
                to=[recipient_email],
            )
            email.content_subtype = 'html'
            
            # Try to attach PDF
            try:
                from weasyprint import HTML
                html_string = render_to_string('finance/proforma_pdf.html', {'document': proforma})
                pdf = HTML(string=html_string, base_url=str(settings.BASE_DIR))
                pdf_bytes = pdf.write_pdf()
                email.attach(
                    f'proforma-{proforma.proforma_number}.pdf',
                    pdf_bytes,
                    'application/pdf'
                )
            except ImportError:
                pass  # Continue without PDF if WeasyPrint is not available
            
            # Send email
            email.send()
            
            # Update sent date
            proforma.sent_date = timezone.now()
            proforma.save()
            
            return True, "Email sent successfully"
            
        except Exception as e:
            return False, f"Error sending email: {str(e)}"
