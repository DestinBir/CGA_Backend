"""
Finance Services - Business logic for invoices and proformas
"""

from datetime import timedelta
from django.utils import timezone
from django.db.models import Sum, Q, Count
from django.conf import settings
from decimal import Decimal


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
    def get_ovverdue_invoices():
        """Get all overdue invoices (past due date and not paid)"""
        from .models import Invoice
        from core.status import InvoiceStatus
        
        today = timezone.now().date()
        return Invoice.objects.filter(
            due_date__lt=today,
            status__in=[InvoiceStatus.ISSUED, InvoiceStatus.PARTIALLY_PAID]
        )
    
    @staticmethod
    def calculate_client_total_revenue(client):
        """Calculate total revenue from a client"""
        from .models import Invoice
        from core.status import InvoiceStatus
        
        total = Invoice.objects.filter(
            client=client,
            status=InvoiceStatus.PAID
        ).aggregate(total=Sum('amount'))['total'] or 0
        
        return Decimal(str(total))
    
    @staticmethod
    def get_client_invoice_statistics(client):
        """Get comprehensive invoice statistics for a client"""
        from .models import Invoice, Payment
        from core.status import InvoiceStatus
        
        invoices = Invoice.objects.filter(client=client)
        
        stats = {
            'total_invoices': invoices.count(),
            'paid_invoices': invoices.filter(status=InvoiceStatus.PAID).count(),
            'pending_invoices': invoices.filter(status=InvoiceStatus.ISSUED).count(),
            'draft_invoices': invoices.filter(status=InvoiceStatus.DRAFT).count(),
            'total_amount': invoices.aggregate(Sum('amount'))['amount__sum'] or 0,
            'paid_amount': invoices.filter(status=InvoiceStatus.PAID).aggregate(Sum('amount'))['amount__sum'] or 0,
            'pending_amount': invoices.filter(status=InvoiceStatus.ISSUED).aggregate(Sum('amount'))['amount__sum'] or 0,
            'overdue_amount': 0,
        }
        
        # Calculate overdue
        today = timezone.now().date()
        overdue = invoices.filter(
            due_date__lt=today,
            status__in=[InvoiceStatus.ISSUED, InvoiceStatus.PARTIALLY_PAID]
        ).aggregate(Sum('amount'))['amount__sum'] or 0
        stats['overdue_amount'] = overdue
        
        return stats
    
    @staticmethod
    def mark_invoice_as_paid(invoice, payment_amount=None, payment_method='bank_transfer', user=None):
        """
        Mark an invoice as paid
        
        Args:
            invoice: Invoice instance
            payment_amount: Amount paid (default: invoice.total_amount)
            payment_method: Method of payment
            user: User recording the payment
            
        Returns:
            Payment instance created
        """
        from .models import Invoice, Payment
        from core.status import InvoiceStatus
        
        if payment_amount is None:
            payment_amount = invoice.total_amount
        
        # Create payment record
        payment = Payment.objects.create(
            client=invoice.client,
            invoice=invoice,
            amount=payment_amount,
            payment_method=payment_method,
            payment_date=timezone.now().date(),
            recorded_by=user,
        )
        
        # Update invoice status
        invoice.status = InvoiceStatus.PAID
        invoice.save(update_fields=['status', 'updated_at'])
        
        return payment
    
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
        from core.status import InvoiceStatus
        
        query = Invoice.objects.filter(
            issue_date__range=[start_date, end_date],
            status=InvoiceStatus.PAID
        )
        
        if client:
            query = query.filter(client=client)
        
        stats = {
            'total_revenue': query.aggregate(Sum('amount'))['amount__sum'] or 0,
            'invoice_count': query.count(),
            'average_invoice': 0,
        }
        
        if stats['invoice_count'] > 0:
            stats['average_invoice'] = stats['total_revenue'] / stats['invoice_count']
        
        return stats


class ProformaService:
    """Service for proforma operations"""
    
    @staticmethod
    def generate_proforma_number():
        """
        Generate a unique proforma number with format: PF-YYYY-MM-XXXXX
        Example: PF-2026-03-00001
        """
        from finance.proforma import Proforma
        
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
        from finance.proforma import Proforma
        
        today = timezone.now().date()
        return Proforma.objects.filter(
            expiry_date__lt=today,
            converted_to_invoice__isnull=True
        )
    
    @staticmethod
    def get_pending_proformas(client=None):
        """Get pending (not yet converted) proformas"""
        from finance.proforma import Proforma
        from core.status import InvoiceStatus
        
        query = Proforma.objects.filter(
            converted_to_invoice__isnull=True,
            status__in=[InvoiceStatus.DRAFT, InvoiceStatus.ISSUED]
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
        from finance.proforma import Proforma
        from core.status import InvoiceStatus
        
        proformas = Proforma.objects.filter(client=client)
        
        stats = {
            'total_proformas': proformas.count(),
            'sent_proformas': proformas.filter(status=InvoiceStatus.ISSUED).count(),
            'converted_proformas': proformas.filter(status=InvoiceStatus.ACCEPTED).count(),
            'rejected_proformas': proformas.filter(status=InvoiceStatus.CANCELLED).count(),
            'draft_proformas': proformas.filter(status=InvoiceStatus.DRAFT).count(),
            'expired_proformas': proformas.filter(
                expiry_date__lt=timezone.now().date(),
                converted_to_invoice__isnull=True
            ).count(),
            'total_amount': proformas.aggregate(Sum('amount'))['amount__sum'] or 0,
        }
        
        return stats


class FinanceReportService:
    """Service for generating comprehensive finance reports"""
    
    @staticmethod
    def get_dashboard_summary():
        """Get financial summary for dashboard"""
        from .models import Invoice, Payment
        from core.status import InvoiceStatus
        
        today = timezone.now().date()
        
        # Invoices
        paid_invoices = Invoice.objects.filter(status=InvoiceStatus.PAID)
        pending_invoices = Invoice.objects.filter(status=InvoiceStatus.ISSUED)
        overdue_invoices = Invoice.objects.filter(
            due_date__lt=today,
            status__in=[InvoiceStatus.ISSUED, InvoiceStatus.PARTIALLY_PAID]
        )
        
        summary = {
            'total_revenue': paid_invoices.aggregate(Sum('amount'))['amount__sum'] or 0,
            'pending_revenue': pending_invoices.aggregate(Sum('amount'))['amount__sum'] or 0,
            'overdue_revenue': overdue_invoices.aggregate(Sum('amount'))['amount__sum'] or 0,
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
        from core.status import InvoiceStatus
        from django.db.models import Sum
        from django.db.models.functions import TruncMonth
        
        data = Invoice.objects.filter(
            status=InvoiceStatus.PAID,
            issue_date__gte=timezone.now() - timedelta(days=365)
        ).annotate(
            month=TruncMonth('issue_date')
        ).values('month').annotate(
            total=Sum('amount'),
            count=Count('id')
        ).order_by('month')
        
        return list(data)
    
    @staticmethod
    def get_top_clients(limit=10):
        """Get top clients by revenue"""
        from .models import Invoice
        from core.status import InvoiceStatus
        from django.db.models import Q
        
        data = Invoice.objects.filter(
            status=InvoiceStatus.PAID
        ).values('client__id', 'client__name').annotate(
            total_revenue=Sum('amount'),
            invoice_count=Count('id')
        ).order_by('-total_revenue')[:limit]
        
        return list(data)
