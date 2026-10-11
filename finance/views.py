from functools import wraps

from django.shortcuts import render, get_object_or_404, redirect
from django.http import FileResponse, HttpResponse, JsonResponse
from django.contrib.auth.views import redirect_to_login
from django.contrib import messages
from django.views.generic import ListView, DetailView, CreateView, UpdateView, DeleteView
from django.contrib.auth.mixins import LoginRequiredMixin
from django.urls import reverse_lazy
from django.db.models import Q, Sum, Count
from django.db import transaction
from django.utils import timezone
from django.views.decorators.http import require_http_methods
from datetime import timedelta

from .models import Invoice, Payment, InvoiceLineItem, Expense
from finance.models import Proforma
from finance.models import ProformaLineItem
from .forms import InvoiceForm, InvoiceLineItemFormSet, ProformaForm, ProformaLineItemFormSet, PaymentForm
from .pdf_generator import InvoicePDFGenerator, BulkPDFGenerator
from .services import InvoiceService, ProformaService, FinanceReportService
from .services import _sum_document_totals
from core.status import InvoiceStatus
from core.status.enums import get_allowed_transitions
from clients.models import Client


# Finance data is restricted to finance, direction and admin roles.
FINANCE_ROLES = ('admin', 'direction', 'finance')


class FinanceAccessMixin(LoginRequiredMixin):
    """Restrict access to finance-eligible roles."""

    def dispatch(self, request, *args, **kwargs):
        if not request.user.is_authenticated:
            return self.handle_no_permission()
        if request.user.role not in FINANCE_ROLES:
            messages.error(request, "Accès réservé à la finance, à la direction et aux administrateurs.")
            return redirect('dashboard:home')
        return super().dispatch(request, *args, **kwargs)


def finance_required(view_func):
    """Function-view equivalent of FinanceAccessMixin."""
    @wraps(view_func)
    def _wrapped(request, *args, **kwargs):
        if not request.user.is_authenticated:
            return redirect_to_login(request.get_full_path())
        if request.user.role not in FINANCE_ROLES:
            messages.error(request, "Accès réservé à la finance, à la direction et aux administrateurs.")
            return redirect('dashboard:home')
        return view_func(request, *args, **kwargs)
    return _wrapped


# ============================================================================
# Invoice Views
# ============================================================================

class InvoiceListView(FinanceAccessMixin, ListView):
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
        
        # Filter by sent status
        sent = self.request.GET.get('sent')
        if sent == 'yes':
            queryset = queryset.exclude(sent_date__isnull=True)
        elif sent == 'no':
            queryset = queryset.filter(sent_date__isnull=True)
        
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
            'overdue': len(InvoiceService.get_overdue_invoices()),
        }
        
        # Add revenue data
        context['revenue'] = {
            'total': _sum_document_totals(Invoice.objects.filter(status=InvoiceStatus.PAID).prefetch_related('line_items')),
            'pending': _sum_document_totals(Invoice.objects.filter(status=InvoiceStatus.SENT).prefetch_related('line_items')),
        }
        
        return context


class InvoiceDetailView(FinanceAccessMixin, DetailView):
    """Display invoice details with PDF download option"""
    model = Invoice
    template_name = 'dashboard/finance/invoice_view.html'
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
        
        # Add line items
        context['line_items'] = invoice.line_items.all().order_by('order')
        context['allowed_statuses'] = get_allowed_transitions(InvoiceStatus, invoice.status)
        if invoice.is_overdue:
            context['days_overdue'] = (timezone.now().date() - invoice.due_date).days
        
        return context


class InvoiceCreateView(FinanceAccessMixin, CreateView):
    """Create a new invoice with line items"""
    model = Invoice
    form_class = InvoiceForm
    template_name = 'dashboard/finance/invoice_form.html'
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        if 'formset' not in context:
            context['formset'] = InvoiceLineItemFormSet(self.request.POST or None, instance=self.object)
        return context
    
    def form_valid(self, form):
        context = self.get_context_data()
        formset = context['formset']
        
        if not formset.is_valid():
            return self.render_to_response(self.get_context_data(form=form, formset=formset))
        
        if form.cleaned_data.get('create_new_client'):
            client, created = Client.objects.get_or_create(
                email=form.cleaned_data.get('client_email'),
                defaults={
                    'name': form.cleaned_data.get('client_name'),
                    'phone': form.cleaned_data.get('client_phone'),
                    'contact_person': form.cleaned_data.get('client_name'),
                    'created_by': self.request.user,
                }
            )
            form.instance.client = client
        else:
            form.instance.client = form.cleaned_data.get('client')
        form.instance.project = form.cleaned_data.get('project')
        form.instance.created_by = self.request.user
        
        with transaction.atomic():
            self.object = form.save()
            formset.instance = self.object
            formset.save()
            from dashboard.views import _sync_document_amount
            _sync_document_amount(self.object)
        
        return redirect(self.get_success_url())
    
    def get_success_url(self):
        return reverse_lazy('finance:invoice_detail', kwargs={'pk': self.object.pk})


class InvoiceUpdateView(FinanceAccessMixin, UpdateView):
    """Update an invoice with line items"""
    model = Invoice
    form_class = InvoiceForm
    template_name = 'dashboard/finance/invoice_form.html'
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        if 'formset' not in context:
            context['formset'] = InvoiceLineItemFormSet(self.request.POST or None, instance=self.object)
        return context
    
    def form_valid(self, form):
        context = self.get_context_data()
        formset = context['formset']
        
        if formset.is_valid():
            form.instance.client = form.cleaned_data.get('client')
            form.instance.project = form.cleaned_data.get('project')
            self.object = form.save()
            formset.instance = self.object
            formset.save()
            return redirect(self.get_success_url())
        else:
            return self.form_invalid(form)
    
    def get_success_url(self):
        return reverse_lazy('finance:invoice_detail', kwargs={'pk': self.object.pk})


@finance_required
def download_invoice_pdf(request, invoice_id):
    """Download invoice as PDF (A4 format)"""
    invoice = get_object_or_404(Invoice, id=invoice_id)
    
    try:
        generator = InvoicePDFGenerator()
        pdf = generator.generate_invoice_pdf(invoice)
        
        response = HttpResponse(pdf, content_type='application/pdf')
        response['Content-Disposition'] = f'attachment; filename="invoice_{invoice.invoice_number}.pdf"'
        
        return response
    except Exception as e:
        import logging
        logger = logging.getLogger(__name__)
        logger.error(f'Error generating invoice PDF: {str(e)}', exc_info=True)
        return HttpResponse('Une erreur est survenue lors de la génération du PDF.', status=500)


@finance_required
def download_proforma_pdf(request, proforma_id):
    """Download proforma as PDF (A4 format)"""
    proforma = get_object_or_404(Proforma, id=proforma_id)
    
    try:
        generator = InvoicePDFGenerator()
        pdf = generator.generate_proforma_pdf(proforma)
        
        response = HttpResponse(pdf, content_type='application/pdf')
        response['Content-Disposition'] = f'attachment; filename="proforma_{proforma.proforma_number}.pdf"'
        
        return response
    except Exception as e:
        import logging
        logger = logging.getLogger(__name__)
        logger.error(f'Error generating proforma PDF: {str(e)}', exc_info=True)
        return HttpResponse('Une erreur est survenue lors de la génération du PDF.', status=500)


@finance_required
@require_http_methods(["POST"])
def send_invoice_email(request, invoice_id):
    """Send invoice via email to client"""
    invoice = get_object_or_404(Invoice, id=invoice_id)
    
    try:
        success, message = InvoiceService.send_invoice_to_client(invoice, send_pdf=True)
        
        if success:
            return JsonResponse({
                'success': True,
                'message': message,
                'sent_date': invoice.sent_date.isoformat() if invoice.sent_date else None
            })
        else:
            return JsonResponse({
                'success': False,
                'error': message
            }, status=400)
    except Exception as e:
        return JsonResponse({
            'success': False,
            'error': f'Error sending invoice: {str(e)}'
        }, status=400)


@finance_required
@require_http_methods(["POST"])
def send_proforma_email(request, proforma_id):
    """Send proforma via email to client"""
    proforma = get_object_or_404(Proforma, id=proforma_id)
    
    try:
        success, message = ProformaService.send_proforma_to_client(proforma, send_pdf=True)
        
        if success:
            return JsonResponse({
                'success': True,
                'message': message,
                'sent_date': proforma.sent_date.isoformat() if proforma.sent_date else None
            })
        else:
            return JsonResponse({
                'success': False,
                'error': message
            }, status=400)
    except Exception as e:
        return JsonResponse({
            'success': False,
            'error': f'Error sending proforma: {str(e)}'
        }, status=400)


# ============================================================================
# Proforma Views
# ============================================================================

class ProformaListView(FinanceAccessMixin, ListView):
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


class ProformaDetailView(FinanceAccessMixin, DetailView):
    """Display proforma details"""
    model = Proforma
    template_name = 'dashboard/finance/proforma_view.html'
    context_object_name = 'proforma'
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        proforma = self.get_object()
        
        # Check if converted to invoice
        if proforma.converted_to_invoice:
            context['invoice'] = proforma.converted_to_invoice
        
        # Add line items
        context['line_items'] = proforma.line_items.all().order_by('order')
        
        context['is_expired'] = proforma.is_expired
        context['allowed_statuses'] = get_allowed_transitions(InvoiceStatus, proforma.status)
        if not proforma.is_expired:
            context['days_remaining'] = max(0, (proforma.expiry_date - timezone.now().date()).days)
        
        return context


class ProformaCreateView(FinanceAccessMixin, CreateView):
    """Create a new proforma with line items"""
    model = Proforma
    form_class = ProformaForm
    template_name = 'dashboard/finance/proforma_form.html'
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        if 'formset' not in context:
            context['formset'] = ProformaLineItemFormSet(self.request.POST or None, instance=self.object)
        return context
    
    def form_valid(self, form):
        context = self.get_context_data()
        formset = context['formset']
        
        if not formset.is_valid():
            return self.render_to_response(self.get_context_data(form=form, formset=formset))
        
        if form.cleaned_data.get('create_new_client'):
            client, created = Client.objects.get_or_create(
                email=form.cleaned_data.get('client_email'),
                defaults={
                    'name': form.cleaned_data.get('client_name'),
                    'phone': form.cleaned_data.get('client_phone'),
                    'contact_person': form.cleaned_data.get('client_name'),
                    'created_by': self.request.user,
                }
            )
            form.instance.client = client
        else:
            form.instance.client = form.cleaned_data.get('client')
        form.instance.project = form.cleaned_data.get('project')
        form.instance.created_by = self.request.user
        
        with transaction.atomic():
            self.object = form.save()
            formset.instance = self.object
            formset.save()
            from dashboard.views import _sync_document_amount
            _sync_document_amount(self.object)
        
        return redirect(self.get_success_url())
    
    def get_success_url(self):
        return reverse_lazy('finance:proforma_detail', kwargs={'pk': self.object.pk})


class ProformaUpdateView(FinanceAccessMixin, UpdateView):
    """Update a proforma with line items"""
    model = Proforma
    form_class = ProformaForm
    template_name = 'dashboard/finance/proforma_form.html'
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        if 'formset' not in context:
            context['formset'] = ProformaLineItemFormSet(self.request.POST or None, instance=self.object)
        return context
    
    def form_valid(self, form):
        context = self.get_context_data()
        formset = context['formset']
        
        if formset.is_valid():
            form.instance.client = form.cleaned_data.get('client')
            form.instance.project = form.cleaned_data.get('project')
            self.object = form.save()
            formset.instance = self.object
            formset.save()
            return redirect(self.get_success_url())
        else:
            return self.form_invalid(form)
    
    def get_success_url(self):
        return reverse_lazy('finance:proforma_detail', kwargs={'pk': self.object.pk})


@finance_required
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

@finance_required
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


class InvoiceDeleteView(FinanceAccessMixin, DeleteView):
    """Delete an invoice"""
    model = Invoice
    template_name = 'dashboard/finance/confirm_delete.html'
    context_object_name = 'invoice'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['cancel_url'] = reverse_lazy('finance:invoice_detail', kwargs={'pk': self.object.pk})
        return context

    def get_success_url(self):
        return reverse_lazy('finance:invoice_list')

    def delete(self, request, *args, **kwargs):
        messages.success(request, 'Facture supprimée avec succès.')
        return super().delete(request, *args, **kwargs)


class ProformaDeleteView(FinanceAccessMixin, DeleteView):
    """Delete a proforma"""
    model = Proforma
    template_name = 'dashboard/finance/confirm_delete.html'
    context_object_name = 'proforma'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['cancel_url'] = reverse_lazy('finance:proforma_detail', kwargs={'pk': self.object.pk})
        return context

    def get_success_url(self):
        return reverse_lazy('finance:proforma_list')

    def delete(self, request, *args, **kwargs):
        messages.success(request, 'Proforma supprimé avec succès.')
        return super().delete(request, *args, **kwargs)


# ============================================================================
# Expense Views
# ============================================================================

class ExpenseListView(FinanceAccessMixin, ListView):
    """List all expenses with filtering"""
    model = Expense
    template_name = 'dashboard/finance/expense_list.html'
    context_object_name = 'expenses'
    paginate_by = 20

    def get_queryset(self):
        queryset = Expense.objects.select_related('project', 'recorded_by')

        category = self.request.GET.get('category')
        if category:
            queryset = queryset.filter(category=category)

        search = self.request.GET.get('search')
        if search:
            queryset = queryset.filter(description__icontains=search)

        return queryset.order_by('-expense_date')

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['total_expenses'] = Expense.objects.aggregate(
            total=Sum('amount')
        )['total'] or 0
        context['categories'] = Expense.EXPENSE_CATEGORY
        context['create_url'] = reverse_lazy('finance:expense_create')
        return context


class ExpenseCreateView(FinanceAccessMixin, CreateView):
    """Create a new expense"""
    model = Expense
    template_name = 'dashboard/finance/expense_form.html'
    fields = ['category', 'description', 'amount', 'expense_date', 'project', 'receipt', 'notes']

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['page_title'] = 'Nouvelle dépense'
        return context

    def form_valid(self, form):
        form.instance.recorded_by = self.request.user
        messages.success(self.request, 'Dépense créée avec succès.')
        return super().form_valid(form)

    def get_success_url(self):
        return reverse_lazy('finance:expense_list')


class ExpenseUpdateView(FinanceAccessMixin, UpdateView):
    """Update an expense"""
    model = Expense
    template_name = 'dashboard/finance/expense_form.html'
    fields = ['category', 'description', 'amount', 'expense_date', 'project', 'receipt', 'notes']

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['page_title'] = 'Modifier la dépense'
        return context

    def form_valid(self, form):
        messages.success(self.request, 'Dépense mise à jour avec succès.')
        return super().form_valid(form)

    def get_success_url(self):
        return reverse_lazy('finance:expense_list')


class ExpenseDeleteView(FinanceAccessMixin, DeleteView):
    """Delete an expense"""
    model = Expense
    template_name = 'dashboard/finance/confirm_delete.html'
    context_object_name = 'expense'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['cancel_url'] = reverse_lazy('finance:expense_list')
        return context

    def get_success_url(self):
        return reverse_lazy('finance:expense_list')

    def delete(self, request, *args, **kwargs):
        messages.success(request, 'Dépense supprimée avec succès.')
        return super().delete(request, *args, **kwargs)


# ============================================================================
# Finance Dashboard
# ============================================================================

@finance_required
def finance_dashboard(request):
    """Finance module dashboard with comprehensive status grouping and statistics"""
    
    # ========== INVOICES BY STATUS ==========
    invoices_draft = Invoice.objects.filter(status=InvoiceStatus.DRAFT).order_by('-issue_date')
    invoices_sent = Invoice.objects.filter(status=InvoiceStatus.SENT).order_by('-issue_date')
    invoices_paid = Invoice.objects.filter(status=InvoiceStatus.PAID).order_by('-issue_date')
    invoices_canceled = Invoice.objects.filter(status=InvoiceStatus.CANCELLED).order_by('-issue_date')
    
    # Calculate invoice statistics
    invoice_stats = {
        'draft': {
            'count': invoices_draft.count(),
            'amount': sum(inv.total_amount or inv.amount for inv in invoices_draft) or 0,
        },
        'sent': {
            'count': invoices_sent.count(),
            'amount': sum(inv.total_amount or inv.amount for inv in invoices_sent) or 0,
            'sent_status': {
                'sent': invoices_sent.exclude(sent_date__isnull=True).count(),
                'unsent': invoices_sent.filter(sent_date__isnull=True).count(),
            }
        },
        'paid': {
            'count': invoices_paid.count(),
            'amount': sum(inv.total_amount or inv.amount for inv in invoices_paid) or 0,
        },
        'canceled': {
            'count': invoices_canceled.count(),
            'amount': sum(inv.total_amount or inv.amount for inv in invoices_canceled) or 0,
        },
    }
    
    # ========== PROFORMAS BY STATUS ==========
    proformas_draft = Proforma.objects.filter(status=InvoiceStatus.DRAFT).order_by('-issue_date')
    proformas_sent = Proforma.objects.filter(status=InvoiceStatus.SENT).order_by('-issue_date')
    proformas_canceled = Proforma.objects.filter(status=InvoiceStatus.CANCELLED).order_by('-issue_date')
    
    # Calculate proforma statistics
    expired_proformas = []
    proforma_stats = {
        'draft': {
            'count': proformas_draft.count(),
            'amount': sum(pf.total_amount or pf.amount for pf in proformas_draft) or 0,
        },
        'sent': {
            'count': proformas_sent.count(),
            'amount': sum(pf.total_amount or pf.amount for pf in proformas_sent) or 0,
            'sent_status': {
                'sent': proformas_sent.exclude(sent_date__isnull=True).count(),
                'unsent': proformas_sent.filter(sent_date__isnull=True).count(),
            },
            'expired': 0,
        },
        'canceled': {
            'count': proformas_canceled.count(),
            'amount': sum(pf.total_amount or pf.amount for pf in proformas_canceled) or 0,
        },
    }
    
    # Check for expired proformas
    for pf in proformas_sent:
        if pf.is_expired:
            expired_proformas.append(pf)
            proforma_stats['sent']['expired'] += 1
    
    # ========== OVERDUE INVOICES ==========
    overdue_invoices = []
    for invoice in invoices_sent:
        if invoice.due_date and invoice.due_date < timezone.now().date():
            overdue_invoices.append(invoice)
    
    # ========== SUMMARY STATISTICS ==========
    all_invoices = Invoice.objects.exclude(status=InvoiceStatus.CANCELLED)
    all_proformas = Proforma.objects.exclude(status=InvoiceStatus.CANCELLED)
    
    summary = {
        'total_revenue': sum(inv.total_amount or inv.amount for inv in invoices_paid) or 0,
        'pending_revenue': sum(inv.total_amount or inv.amount for inv in invoices_sent) or 0,
        'overdue_revenue': sum(inv.total_amount or inv.amount for inv in overdue_invoices) or 0,
        'invoice_count': {
            'total': all_invoices.count(),
            'paid': invoices_paid.count(),
            'pending': invoices_sent.count(),
        },
    }
    
    # ========== EXPENSES ==========
    all_expenses = Expense.objects.all()
    total_expenses = all_expenses.aggregate(total=Sum('amount'))['total'] or 0
    EXPENSE_CATEGORY_DISPLAY = dict(Expense.EXPENSE_CATEGORY)
    expense_by_category = (
        all_expenses.values('category')
        .annotate(total=Sum('amount'), count=Count('id'))
        .order_by('-total')
    )
    for ec in expense_by_category:
        ec['label'] = EXPENSE_CATEGORY_DISPLAY.get(ec['category'], ec['category'])
    recent_expenses = all_expenses.order_by('-expense_date')[:5]

    # ========== PAYMENTS ==========
    all_payments = Payment.objects.all()
    total_payments = all_payments.aggregate(total=Sum('amount'))['total'] or 0
    recent_payments = all_payments.select_related('client').order_by('-payment_date')[:5]
    PAYMENT_METHOD_DISPLAY = dict(Payment.PAYMENT_METHOD)
    payment_by_method = (
        all_payments.values('payment_method')
        .annotate(total=Sum('amount'), count=Count('id'))
        .order_by('-total')
    )
    for pm in payment_by_method:
        pm['label'] = PAYMENT_METHOD_DISPLAY.get(pm['payment_method'], pm['payment_method'])

    # ========== MONTHLY TRENDS (last 6 months) ==========
    today = timezone.now().date()
    monthly_data = []
    for i in range(5, -1, -1):
        first = today.replace(day=1) - timedelta(days=30 * i)
        last = (first + timedelta(days=35)).replace(day=1) - timedelta(days=1)
        month_label = first.strftime('%m/%y')
        rev = all_payments.filter(payment_date__gte=first, payment_date__lte=last) \
            .aggregate(total=Sum('amount'))['total'] or 0
        exp = all_expenses.filter(expense_date__gte=first, expense_date__lte=last) \
            .aggregate(total=Sum('amount'))['total'] or 0
        monthly_data.append({'label': month_label, 'revenue': rev, 'expense': exp})

    # ========== NET PROFIT ==========
    net_profit = total_payments - total_expenses

    # ========== OVERDUE AMOUNT ==========
    overdue_amount = sum(inv.total_amount or inv.amount for inv in overdue_invoices)

    # ========== PENDING AMOUNT ==========
    pending_amount = sum(inv.total_amount or inv.amount for inv in invoices_sent)

    context = {
        # Summary statistics
        'summary': summary,

        # Revenue / Expenses / Profit
        'total_revenue': total_payments,
        'total_expenses': total_expenses,
        'net_profit': net_profit,
        'pending_amount': pending_amount,
        'overdue_amount': overdue_amount,

        # Invoice data
        'invoice_stats': invoice_stats,
        'invoices_draft': invoices_draft[:5],
        'invoices_sent': invoices_sent[:5],
        'invoices_paid': invoices_paid[:5],
        'invoices_canceled': invoices_canceled[:5],

        # Proforma data
        'proforma_stats': proforma_stats,
        'proformas_draft': proformas_draft[:5],
        'proformas_sent': proformas_sent[:5],
        'proformas_canceled': proformas_canceled[:5],

        # Expenses
        'expense_by_category': expense_by_category,
        'recent_expenses': recent_expenses,

        # Payments
        'payment_by_method': payment_by_method,
        'recent_payments': recent_payments,

        # Trends
        'monthly_data': monthly_data,

        # Alerts
        'overdue_invoices': overdue_invoices[:10],
        'expired_proformas': expired_proformas[:10],
    }

    return render(request, 'dashboard/finance/dashboard.html', context)
