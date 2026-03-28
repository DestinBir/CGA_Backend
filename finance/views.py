from django.shortcuts import render, get_object_or_404, redirect
from django.http import FileResponse, HttpResponse, JsonResponse
from django.contrib.auth.decorators import login_required
from django.views.generic import ListView, DetailView, CreateView, UpdateView
from django.contrib.auth.mixins import LoginRequiredMixin
from django.urls import reverse_lazy
from django.db.models import Q, Sum, Count
from django.utils import timezone
from datetime import timedelta

from .models import Invoice, Payment
from finance.proforma import Proforma
from .pdf_generator import InvoicePDFGenerator, BulkPDFGenerator
from .services import InvoiceService, ProformaService, FinanceReportService
from core.status import InvoiceStatus


# ============================================================================
# Invoice Views
# ============================================================================

class InvoiceListView(LoginRequiredMixin, ListView):
    """List all invoices with filtering and statistics"""
    model = Invoice
    template_name = 'dashboard/finance/invoice_list.html'
    context_object_name = 'invoices'
    paginate_by = 20
    
    def get_queryset(self):
        queryset = Invoice.objects.all().select_related('client', 'project', 'created_by')
        
        # Filter by status
        status = self.request.GET.get('status')
        if status:
            queryset = queryset.filter(status=status)
        
        # Filter by client
        client_id = self.request.GET.get('client')
        if client_id:
            queryset = queryset.filter(client_id=client_id)
        
        # Search
        search = self.request.GET.get('search')
        if search:
            queryset = queryset.filter(
                Q(invoice_number__icontains=search) |
                Q(client__name__icontains=search)
            )
        
        return queryset.order_by('-issue_date')
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        
        # Add statistics
        context['stats'] = {
            'total': Invoice.objects.count(),
            'paid': Invoice.objects.filter(status=InvoiceStatus.PAID).count(),
            'pending': Invoice.objects.filter(status=InvoiceStatus.SENT).count(),
            'overdue': len(InvoiceService.get_ovverdue_invoices()),
        }
        
        # Add revenue data
        context['revenue'] = {
            'total': sum(inv.amount for inv in Invoice.objects.filter(status=InvoiceStatus.PAID)),
            'pending': sum(inv.amount for inv in Invoice.objects.filter(status=InvoiceStatus.SENT)),
        }
        
        return context


class InvoiceDetailView(LoginRequiredMixin, DetailView):
    """Display invoice details with PDF download option"""
    model = Invoice
    template_name = 'dashboard/finance/invoice_detail.html'
    context_object_name = 'invoice'
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        invoice = self.get_object()
        
        # Add related payments
        context['payments'] = invoice.payments.all()
        
        # Add payment statistics
        context['payment_stats'] = {
            'total_paid': sum(p.amount for p in invoice.payments.all()),
            'remaining': invoice.total_amount - sum(p.amount for p in invoice.payments.all()),
        }
        
        return context


@login_required
def download_invoice_pdf(request, invoice_id):
    """Download invoice as PDF"""
    invoice = get_object_or_404(Invoice, id=invoice_id)
    
    try:
        generator = InvoicePDFGenerator()
        pdf = generator.generate_invoice_pdf(invoice)
        
        response = HttpResponse(pdf, content_type='application/pdf')
        response['Content-Disposition'] = f'attachment; filename="invoice_{invoice.invoice_number}.pdf"'
        
        return response
    except Exception as e:
        return HttpResponse(f'Error generating PDF: {str(e)}', status=400)


@login_required
def download_proforma_pdf(request, proforma_id):
    """Download proforma as PDF"""
    proforma = get_object_or_404(Proforma, id=proforma_id)
    
    try:
        generator = InvoicePDFGenerator()
        pdf = generator.generate_proforma_pdf(proforma)
        
        response = HttpResponse(pdf, content_type='application/pdf')
        response['Content-Disposition'] = f'attachment; filename="proforma_{proforma.proforma_number}.pdf"'
        
        return response
    except Exception as e:
        return HttpResponse(f'Error generating PDF: {str(e)}', status=400)


@login_required
def send_invoice_email(request, invoice_id):
    """Send invoice via email to client"""
    from core.notifications.email import send_email_with_template
    
    invoice = get_object_or_404(Invoice, id=invoice_id)
    
    try:
        # Generate PDF
        generator = InvoicePDFGenerator()
        pdf = generator.generate_invoice_pdf(invoice)
        
        # Send email with PDF attachment
        from django.core.mail import EmailMessage
        
        email = EmailMessage(
            subject=f'Invoice {invoice.invoice_number} from {invoice.client.name}',
            body=f'Dear {invoice.client.name},\n\nPlease find attached your invoice {invoice.invoice_number}.\n\nThank you!',
            from_email='newsletter@codegrowthalive.com',
            to=[invoice.client.email if invoice.client.email else 'contact@example.com'],
        )
        
        email.attach(f'invoice_{invoice.invoice_number}.pdf', pdf.getvalue(), 'application/pdf')
        email.send()
        
        # Mark as sent
        invoice.status = InvoiceStatus.SENT
        invoice.save()
        
        return JsonResponse({'success': True, 'message': 'Invoice sent successfully'})
    except Exception as e:
        return JsonResponse({'success': False, 'error': str(e)}, status=400)


# ============================================================================
# Proforma Views
# ============================================================================

class ProformaListView(LoginRequiredMixin, ListView):
    """List all proformas"""
    model = Proforma
    template_name = 'dashboard/finance/proforma_list.html'
    context_object_name = 'proformas'
    paginate_by = 20
    
    def get_queryset(self):
        queryset = Proforma.objects.all().select_related('client', 'project', 'created_by')
        
        # Filter by status
        status = self.request.GET.get('status')
        if status:
            queryset = queryset.filter(status=status)
        
        # Search
        search = self.request.GET.get('search')
        if search:
            queryset = queryset.filter(
                Q(proforma_number__icontains=search) |
                Q(client__name__icontains=search)
            )
        
        return queryset.order_by('-issue_date')
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        
        # Add statistics
        context['stats'] = {
            'total': Proforma.objects.count(),
            'sent': Proforma.objects.filter(status=InvoiceStatus.SENT).count(),
            'active': Proforma.objects.exclude(status=InvoiceStatus.CANCELLED).count(),
            'expired': len(ProformaService.get_expired_proformas()),
        }
        
        return context


class ProformaDetailView(LoginRequiredMixin, DetailView):
    """Display proforma details"""
    model = Proforma
    template_name = 'dashboard/finance/proforma_detail.html'
    context_object_name = 'proforma'
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        proforma = self.get_object()
        
        # Check if converted to invoice
        if proforma.converted_to_invoice:
            context['invoice'] = proforma.converted_to_invoice
        
        context['is_expired'] = proforma.is_expired
        
        return context


@login_required
def convert_proforma_to_invoice(request, proforma_id):
    """Convert proforma to actual invoice"""
    proforma = get_object_or_404(Proforma, id=proforma_id)
    
    if request.method == 'POST':
        try:
            invoice = ProformaService.convert_proforma_to_invoice(proforma, request.user)
            return JsonResponse({
                'success': True,
                'message': f'Proforma converted to invoice {invoice.invoice_number}',
                'invoice_id': invoice.id,
            })
        except Exception as e:
            return JsonResponse({'success': False, 'error': str(e)}, status=400)
    
    return redirect('finance:proforma_detail', pk=proforma_id)


# ============================================================================
# Payment Views
# ============================================================================

@login_required
def record_payment(request, invoice_id):
    """Record a payment for an invoice"""
    invoice = get_object_or_404(Invoice, id=invoice_id)
    
    if request.method == 'POST':
        try:
            amount = float(request.POST.get('amount', invoice.total_amount))
            method = request.POST.get('method', 'bank_transfer')
            
            payment = InvoiceService.mark_invoice_as_paid(
                invoice,
                payment_amount=amount,
                payment_method=method,
                user=request.user
            )
            
            return JsonResponse({
                'success': True,
                'message': 'Payment recorded successfully',
                'payment_id': payment.id,
            })
        except Exception as e:
            return JsonResponse({'success': False, 'error': str(e)}, status=400)
    
    return redirect('finance:invoice_detail', pk=invoice_id)


# ============================================================================
# Finance Dashboard
# ============================================================================

@login_required
def finance_dashboard(request):
    """Finance module dashboard with key metrics"""
    context = {
        'summary': FinanceReportService.get_dashboard_summary(),
        'monthly_revenue': FinanceReportService.get_monthly_revenue(),
        'top_clients': FinanceReportService.get_top_clients(5),
        'recent_invoices': Invoice.objects.all().order_by('-issue_date')[:10],
        'pending_proformas': ProformaService.get_pending_proformas()[:10],
        'overdue_invoices': InvoiceService.get_ovverdue_invoices()[:10],
    }
    
    return render(request, 'finance/dashboard.html', context)

