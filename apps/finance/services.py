"""
Finance Services - Business logic for invoices and proformas
"""

from datetime import timedelta
from collections import defaultdict
from django.utils import timezone
from django.db.models import Sum, Q, Count
from django.db import transaction
from django.conf import settings
from django.template.loader import render_to_string
from decimal import Decimal
import logging
from apps.core.status import InvoiceStatus

logger = logging.getLogger(__name__)

REVENUE_TRANSACTION_CATEGORIES = ('other_income',)
EXPENSE_TRANSACTION_CATEGORIES = ('supplier_invoice', 'subscription', 'other')


def _sum_document_totals(documents):
    return sum((document.total_amount for document in documents), Decimal('0'))


class InvoiceService:
    """Service for invoice operations"""
    
    @staticmethod
    def generate_invoice_number():
        """
        Generate a unique invoice number with format: INV-YYYY-MM-XXXXX
        Example: INV-2026-03-00001
        """
        from .models import Invoice
        
        current_date = timezone.now()
        year = current_date.year
        month = current_date.month
        
        # Get count for this month
        month_format = f'{year}-{month:02d}'
        count = Invoice.objects.filter(
            invoice_number__startswith=f'INV-{month_format}'
        ).count() + 1
        
        invoice_number = f'INV-{month_format}-{count:05d}'
        
        # Ensure uniqueness (fallback)
        while Invoice.objects.filter(invoice_number=invoice_number).exists():
            count += 1
            invoice_number = f'INV-{month_format}-{count:05d}'
        
        return invoice_number
    
    @staticmethod
    def get_overdue_invoices():
        """Get all overdue invoices (past due date and not paid)"""
        from .models import Invoice
        from apps.core.status import InvoiceStatus
        
        today = timezone.localdate()
        return Invoice.objects.filter(
            due_date__lt=today,
            status__in=[InvoiceStatus.SENT, InvoiceStatus.PARTIALLY_PAID, InvoiceStatus.OVERDUE],
        )

    @staticmethod
    def invoice_list_statistics():
        from .models import Invoice

        invoices = Invoice.objects.all()
        paid = invoices.filter(status=InvoiceStatus.PAID).prefetch_related('line_items')
        pending = invoices.filter(
            status__in=[InvoiceStatus.SENT, InvoiceStatus.PARTIALLY_PAID, InvoiceStatus.OVERDUE]
        ).prefetch_related('line_items', 'payments')
        stats = {
            'total': invoices.count(),
            'paid': paid.count(),
            'pending': pending.count(),
            'overdue': InvoiceService.get_overdue_invoices().count(),
        }
        revenue = {
            'total': _sum_document_totals(paid),
            'pending': sum((invoice.outstanding_amount for invoice in pending), Decimal('0')),
        }
        return stats, revenue
    
    @staticmethod
    def calculate_client_total_revenue(client):
        """Calculate total revenue from a client"""
        from .models import Invoice
        from apps.core.status import InvoiceStatus
        
        invoices = Invoice.objects.filter(
            client=client,
            status=InvoiceStatus.PAID
        ).prefetch_related('line_items')
        
        return Decimal(str(_sum_document_totals(invoices)))
    
    @staticmethod
    def get_client_invoice_statistics(client):
        """Get comprehensive invoice statistics for a client"""
        from .models import Invoice
        from apps.core.status import InvoiceStatus
        
        invoices = Invoice.objects.filter(client=client)
        
        paid_invoices = invoices.filter(status=InvoiceStatus.PAID).prefetch_related('line_items')
        pending_invoices = invoices.filter(
            status__in=[InvoiceStatus.SENT, InvoiceStatus.PARTIALLY_PAID, InvoiceStatus.OVERDUE]
        ).prefetch_related('line_items', 'payments')

        stats = {
            'total_invoices': invoices.count(),
            'paid_invoices': invoices.filter(status=InvoiceStatus.PAID).count(),
            'pending_invoices': pending_invoices.count(),
            'draft_invoices': invoices.filter(status=InvoiceStatus.DRAFT).count(),
            'total_amount': _sum_document_totals(invoices.prefetch_related('line_items')),
            'paid_amount': _sum_document_totals(paid_invoices),
            'pending_amount': sum((invoice.outstanding_amount for invoice in pending_invoices), Decimal('0')),
            'overdue_amount': 0,
        }
        
        # Calculate overdue
        today = timezone.now().date()
        overdue = pending_invoices.filter(due_date__lt=today)
        overdue = sum((invoice.outstanding_amount for invoice in overdue), Decimal('0'))
        stats['overdue_amount'] = overdue
        
        return stats
    
    @staticmethod
    def mark_invoice_as_paid(invoice, payment_amount=None, payment_method='bank_transfer', user=None):
        """
        Mark an invoice as paid
        
        Args:
            invoice: Invoice instance
            payment_amount: Amount paid (default: outstanding balance)
            payment_method: Method of payment
            user: User recording the payment
            
        Returns:
            Payment instance created
        """
        from .models import Invoice, Payment
        from apps.core.status import InvoiceStatus
        
        paid = invoice.payments.aggregate(total=Sum('amount'))['total'] or Decimal('0')
        remaining = invoice.total_amount - paid
        if payment_amount is None:
            payment_amount = remaining.normalize()
        payment_amount = Decimal(str(payment_amount))
        if payment_amount <= 0:
            raise ValueError("Le montant du paiement doit être positif.")
        if payment_amount > remaining:
            raise ValueError(f"Le paiement dépasse le reste dû ({remaining:.2f}).")
        with transaction.atomic():
            payment = Payment(
                client=invoice.client,
                invoice=invoice,
                amount=payment_amount,
                payment_method=payment_method,
                payment_date=timezone.now().date(),
                recorded_by=user,
            )
            payment.full_clean(exclude=['recorded_by'] if user is None else None)
            payment.save()
        return payment

    @staticmethod
    def financial_totals(start_date=None, end_date=None):
        """Return one accrual-based source of truth for finance dashboards."""
        from .models import Expense, ExternalTransaction, Invoice
        invoice_query = Invoice.objects.exclude(
            status__in=[InvoiceStatus.CANCELLED, InvoiceStatus.DRAFT]
        )
        expense_query = Expense.objects.all()
        if start_date and end_date:
            invoice_query = invoice_query.filter(issue_date__range=(start_date, end_date))
            expense_query = expense_query.filter(expense_date__range=(start_date, end_date))
        revenue = sum((invoice.subtotal for invoice in invoice_query.prefetch_related('line_items')), Decimal('0'))
        expenses = expense_query.aggregate(total=Sum('amount'))['total'] or Decimal('0')
        external = ExternalTransaction.objects.exclude(status='cancelled')
        if start_date and end_date:
            external = external.filter(transaction_date__range=(start_date, end_date))
        revenue += external.filter(
            transaction_type='income', category__in=REVENUE_TRANSACTION_CATEGORIES
        ).aggregate(total=Sum('amount'))['total'] or Decimal('0')
        expenses += external.filter(
            transaction_type='expense', category__in=EXPENSE_TRANSACTION_CATEGORIES
        ).aggregate(total=Sum('amount'))['total'] or Decimal('0')
        return {'revenue': revenue, 'expenses': expenses, 'net_profit': revenue - expenses}
    
    @staticmethod
    def get_revenue_by_period(start_date, end_date, client=None):
        """
        Calculate revenue for a specific period
        
        Args:
            start_date: Start date
            end_date: End date
            client: Optional specific client (all clients if None)
            
        Returns:
            Dictionary with revenue statistics
        """
        from .models import Invoice
        from apps.core.status import InvoiceStatus
        
        query = Invoice.objects.filter(
            issue_date__range=[start_date, end_date],
            status=InvoiceStatus.PAID
        )
        
        if client:
            query = query.filter(client=client)
        
        stats = {
            'total_revenue': _sum_document_totals(query.prefetch_related('line_items')),
            'invoice_count': query.count(),
            'average_invoice': 0,
        }
        
        if stats['invoice_count'] > 0:
            stats['average_invoice'] = stats['total_revenue'] / stats['invoice_count']
        
        return stats
    
    @staticmethod
    def send_invoice_to_client(invoice, send_pdf=True):
        """
        Send invoice to client via email
        
        Args:
            invoice: Invoice instance
            send_pdf: Whether to attach PDF (requires WeasyPrint)
            
        Returns:
            Tuple (success: bool, message: str)
        """
        from django.core.mail import EmailMessage
        from .pdf_service import InvoicePDFGenerator
        
        # Check if client has email
        if not invoice.client.email:
            return False, 'Client has no email address'
        
        try:
            subject = f'Invoice {invoice.invoice_number} - {timezone.now().year}'

            site_url = getattr(settings, 'SITE_URL', 'http://127.0.0.1:8100').rstrip('/')
            context = {
                'invoice': invoice,
                'client': invoice.client,
                'company': {
                    'name': 'Code Growth Alive',
                    'address': 'Bukavu, République Démocratique du Congo',
                    'email': settings.INFO_EMAIL,
                    'website': 'www.codegrowthalive.com',
                },
                'site_url': site_url,
                'pdf_url': f'{site_url}/dashboard/finance/invoices/{invoice.pk}/pdf/',
            }
            html_body = render_to_string('emails/invoice_email.html', context)

            # Create email
            email = EmailMessage(
                subject=subject,
                body=html_body,
                from_email=getattr(settings, 'DEFAULT_FROM_EMAIL', 'noreply@codegrowthalive.com'),
                to=[invoice.client.email],
            )
            email.content_subtype = 'html'
            
            # Attach PDF if requested
            if send_pdf:
                generator = InvoicePDFGenerator()
                pdf_content = generator.generate_invoice_pdf(invoice)
                pdf_content = pdf_content.getvalue() if hasattr(pdf_content, 'getvalue') else pdf_content
                if not isinstance(pdf_content, bytes) or not pdf_content.startswith(b'%PDF-'):
                    logger.error('La génération du PDF de la facture %s a échoué.', invoice.pk)
                    return False, "Impossible de générer le PDF de la facture ; aucun email n'a été envoyé."
                email.attach(f'invoice_{invoice.invoice_number}.pdf', pdf_content, 'application/pdf')
            
            # Send email
            email.send()
            
            # Mark as sent
            invoice.sent_date = timezone.now()
            invoice.save(update_fields=['sent_date', 'updated_at'])
            
            return True, f'Invoice {invoice.invoice_number} sent successfully to {invoice.client.email}'
        
        except Exception:
            logger.exception("Échec de l'envoi de la facture %s.", invoice.pk)
            return False, "L'envoi de la facture a échoué. Contactez l'administrateur."
    
    @staticmethod
    def mark_invoice_as_sent(invoice):
        """
        Mark an invoice as sent (without sending email)
        
        Args:
            invoice: Invoice instance
        """
        invoice.sent_date = timezone.now()
        from apps.core.status import InvoiceStatus
        invoice.status = InvoiceStatus.SENT
        invoice.save(update_fields=['sent_date', 'status', 'updated_at'])


class ProformaService:
    """Service for proforma operations"""
    
    @staticmethod
    def generate_proforma_number():
        """
        Generate a unique proforma number with format: PF-YYYY-MM-XXXXX
        Example: PF-2026-03-00001
        """
        from apps.finance.models import Proforma
        
        current_date = timezone.now()
        year = current_date.year
        month = current_date.month
        
        # Get count for this month
        month_format = f'{year}-{month:02d}'
        count = Proforma.objects.filter(
            proforma_number__startswith=f'PF-{month_format}'
        ).count() + 1
        
        proforma_number = f'PF-{month_format}-{count:05d}'
        
        # Ensure uniqueness (fallback)
        while Proforma.objects.filter(proforma_number=proforma_number).exists():
            count += 1
            proforma_number = f'PF-{month_format}-{count:05d}'
        
        return proforma_number
    
    @staticmethod
    def get_expired_proformas():
        """Get all expired proformas that haven't been converted to invoices"""
        from apps.finance.models import Proforma
        
        today = timezone.now().date()
        return Proforma.objects.filter(
            expiry_date__lt=today,
            converted_to_invoice__isnull=True
        )
    
    @staticmethod
    def get_pending_proformas(client=None):
        """Get pending (not yet converted) proformas"""
        from apps.finance.models import Proforma
        from apps.core.status import InvoiceStatus
        
        query = Proforma.objects.filter(
            converted_to_invoice__isnull=True,
            status__in=[InvoiceStatus.DRAFT, InvoiceStatus.SENT]
        )
        
        if client:
            query = query.filter(client=client)
        
        return query
    
    @staticmethod
    def convert_proforma_to_invoice(proforma, user=None):
        """
        Convert a proforma to an actual invoice
        
        Args:
            proforma: Proforma instance
            user: User performing the conversion
            
        Returns:
            Created Invoice instance
        """
        return proforma.convert_to_invoice(user)
    
    @staticmethod
    def get_client_proforma_statistics(client):
        """Get proforma statistics for a client"""
        from apps.finance.models import Proforma
        from apps.core.status import InvoiceStatus
        
        proformas = Proforma.objects.filter(client=client)
        
        stats = {
            'total_proformas': proformas.count(),
            'sent_proformas': proformas.filter(status=InvoiceStatus.SENT).count(),
            'converted_proformas': proformas.filter(converted_to_invoice__isnull=False).count(),
            'rejected_proformas': proformas.filter(status=InvoiceStatus.CANCELLED).count(),
            'draft_proformas': proformas.filter(status=InvoiceStatus.DRAFT).count(),
            'expired_proformas': proformas.filter(
                expiry_date__lt=timezone.now().date(),
                converted_to_invoice__isnull=True
            ).count(),
            'total_amount': _sum_document_totals(proformas.prefetch_related('line_items')),
        }
        
        return stats
    
    @staticmethod
    def send_proforma_to_client(proforma, send_pdf=True):
        """
        Send proforma to client via email
        
        Args:
            proforma: Proforma instance
            send_pdf: Whether to attach PDF (requires WeasyPrint)
            
        Returns:
            Tuple (success: bool, message: str)
        """
        from django.core.mail import EmailMessage
        from .pdf_service import ProformaPDFGenerator
        
        # Check if client has email
        if not proforma.client.email:
            return False, 'Client has no email address'
        
        try:
            subject = f'Proforma {proforma.proforma_number} - {timezone.now().year}'

            site_url = getattr(settings, 'SITE_URL', 'http://127.0.0.1:8100').rstrip('/')
            context = {
                'proforma': proforma,
                'client': proforma.client,
                'company': {
                    'name': 'Code Growth Alive',
                    'address': 'Bukavu, République Démocratique du Congo',
                    'email': settings.INFO_EMAIL,
                    'website': 'www.codegrowthalive.com',
                },
                'site_url': site_url,
                'pdf_url': f'{site_url}/dashboard/finance/proformas/{proforma.pk}/pdf/',
            }
            html_body = render_to_string('emails/proforma_email.html', context)

            # Create email
            email = EmailMessage(
                subject=subject,
                body=html_body,
                from_email=getattr(settings, 'DEFAULT_FROM_EMAIL', 'noreply@codegrowthalive.com'),
                to=[proforma.client.email],
            )
            email.content_subtype = 'html'
            
            # Attach PDF if requested
            if send_pdf:
                try:
                    generator = ProformaPDFGenerator()
                    pdf_content = generator.generate_proforma_pdf(proforma)
                    email.attach(
                        f'proforma_{proforma.proforma_number}.pdf',
                        pdf_content.getvalue() if hasattr(pdf_content, 'getvalue') else pdf_content,
                        'application/pdf'
                    )
                except Exception as pdf_error:
                    # Continue without PDF if generation fails
                    pass
            
            # Send email
            email.send()
            
            # Mark as sent
            proforma.mark_as_sent()
            
            return True, f'Proforma {proforma.proforma_number} sent successfully to {proforma.client.email}'
        
        except Exception as e:
            return False, f'Error sending proforma: {str(e)}'


class FinanceReportService:
    """Service for generating comprehensive finance reports"""
    
    @staticmethod
    def get_dashboard_summary():
        """Get financial summary for dashboard"""
        from .models import Invoice, Payment
        from apps.core.status import InvoiceStatus
        
        today = timezone.now().date()
        
        # Invoices
        paid_invoices = Invoice.objects.filter(status=InvoiceStatus.PAID)
        pending_invoices = Invoice.objects.filter(status=InvoiceStatus.SENT)
        overdue_invoices = Invoice.objects.filter(
            due_date__lt=today,
            status=InvoiceStatus.SENT
        )
        
        summary = {
            'total_revenue': _sum_document_totals(paid_invoices.prefetch_related('line_items')),
            'pending_revenue': _sum_document_totals(pending_invoices.prefetch_related('line_items')),
            'overdue_revenue': _sum_document_totals(overdue_invoices.prefetch_related('line_items')),
            'invoice_count': {
                'total': Invoice.objects.count(),
                'paid': paid_invoices.count(),
                'pending': pending_invoices.count(),
                'overdue': overdue_invoices.count(),
            },
            'payment_methods': Payment.objects.values('payment_method').annotate(
                count=Count('id'),
                total=Sum('amount')
            ),
        }
        
        return summary
    
    @staticmethod
    def get_monthly_revenue():
        """Get revenue by month for last 12 months"""
        from .models import Invoice
        from apps.core.status import InvoiceStatus
        invoices = Invoice.objects.filter(
            status=InvoiceStatus.PAID,
            issue_date__gte=timezone.now() - timedelta(days=365)
        ).prefetch_related('line_items').order_by('issue_date')

        monthly = defaultdict(lambda: {'total': Decimal('0'), 'count': 0})
        for invoice in invoices:
            month = invoice.issue_date.replace(day=1)
            monthly[month]['total'] += invoice.total_amount
            monthly[month]['count'] += 1

        data = [
            {'month': month, 'total': values['total'], 'count': values['count']}
            for month, values in sorted(monthly.items())
        ]
        
        return list(data)
    
    @staticmethod
    def get_top_clients(limit=10):
        """Get top clients by revenue"""
        from .models import Invoice
        from apps.core.status import InvoiceStatus
        invoices = Invoice.objects.filter(
            status=InvoiceStatus.PAID
        ).select_related('client').prefetch_related('line_items')

        client_totals = {}
        for invoice in invoices:
            client_id = invoice.client_id
            client_totals.setdefault(client_id, {
                'client__id': client_id,
                'client__name': invoice.client.name,
                'total_revenue': Decimal('0'),
                'invoice_count': 0,
            })
            client_totals[client_id]['total_revenue'] += invoice.total_amount
            client_totals[client_id]['invoice_count'] += 1

        data = sorted(
            client_totals.values(),
            key=lambda row: row['total_revenue'],
            reverse=True,
        )[:limit]
        
        return list(data)
