from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.auth.mixins import LoginRequiredMixin
from django.http import HttpResponseRedirect
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse, reverse_lazy
from django.views.generic import CreateView, DeleteView, DetailView, ListView, UpdateView

from apps.core.models import AuditLog
from apps.core.pdf import render_pdf
from apps.settings.models import CompanySettings

from .forms import InvoiceForm, InvoiceItemFormSet
from .models import Invoice


class InvoiceListView(LoginRequiredMixin, ListView):
    model = Invoice
    template_name = 'invoices/list.html'
    context_object_name = 'invoices'
    paginate_by = 20

    def get_queryset(self):
        qs = Invoice.objects.select_related('customer')
        status = self.request.GET.get('status', '').strip()
        if status:
            qs = qs.filter(status=status)
        q = self.request.GET.get('q', '').strip()
        if q:
            qs = qs.filter(number__icontains=q) | qs.filter(customer__name__icontains=q) | qs.filter(
                customer__company__icontains=q
            )
        return qs

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx['statuses'] = Invoice.STATUS_CHOICES
        ctx['status_value'] = self.request.GET.get('status', '')
        ctx['search_term'] = self.request.GET.get('q', '').strip()
        return ctx


class InvoiceCreateView(LoginRequiredMixin, CreateView):
    model = Invoice
    form_class = InvoiceForm
    template_name = 'invoices/form.html'

    def get(self, request, *args, **kwargs):
        self.object = None
        initial = {}
        for key, model_name in (('order', 'apps.orders.models.Order'), ('proforma', 'apps.proformas.models.Proforma')):
            if request.GET.get(key):
                from django.apps import apps as dj_apps
                model = dj_apps.get_model(model_name)
                obj = model.objects.filter(pk=request.GET.get(key)).first()
                if obj:
                    initial[key] = obj
                    initial['customer'] = obj.customer
        form = InvoiceForm(initial=initial)
        return self.render_to_response(self.get_context_data(form=form, formset=InvoiceItemFormSet(prefix="items")))

    def post(self, request, *args, **kwargs):
        self.object = None
        form = InvoiceForm(request.POST)
        formset = InvoiceItemFormSet(request.POST, prefix="items")
        if form.is_valid() and formset.is_valid():
            invoice = form.save(commit=False)
            invoice.created_by = request.user
            invoice.save()
            formset.instance = invoice
            formset.save()
            AuditLog.objects.create(
                user=request.user, action='create', app_label='invoices', model_name='Invoice',
                object_id=invoice.pk, message=f'Facture créée : {invoice.number}',
            )
            messages.success(request, f'Facture {invoice.number} créée.')
            return redirect('invoices:detail', pk=invoice.pk)
        return self.render_to_response(self.get_context_data(form=form, formset=formset))

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx['title'] = 'Nouvelle facture'
        return ctx


class InvoiceUpdateView(LoginRequiredMixin, UpdateView):
    model = Invoice
    form_class = InvoiceForm
    template_name = 'invoices/form.html'
    context_object_name = 'invoice'

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        if self.request.POST:
            ctx['formset'] = InvoiceItemFormSet(self.request.POST, prefix="items", instance=self.object)
        else:
            ctx['formset'] = InvoiceItemFormSet(instance=self.object, prefix="items")
        ctx['title'] = f'Modifier {self.object.number}'
        return ctx

    def form_valid(self, form):
        ctx = self.get_context_data(form=form)
        formset = ctx['formset']
        if not formset.is_valid():
            return self.render_to_response(ctx)
        self.object = form.save()
        formset.instance = self.object
        formset.save()
        messages.success(self.request, 'Facture mise à jour.')
        return HttpResponseRedirect(self.get_success_url())

    def get_success_url(self):
        return reverse('invoices:detail', kwargs={'pk': self.object.pk})


class InvoiceDetailView(LoginRequiredMixin, DetailView):
    model = Invoice
    template_name = 'invoices/detail.html'
    context_object_name = 'invoice'

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx['payments'] = self.object.payments.all()
        return ctx


class InvoiceDeleteView(LoginRequiredMixin, DeleteView):
    model = Invoice
    template_name = 'invoices/confirm_delete.html'
    success_url = reverse_lazy('invoices:list')
    context_object_name = 'invoice'


@login_required
def invoice_action(request, pk, action):
    invoice = get_object_or_404(Invoice, pk=pk)
    actions = {'send': 'sent', 'cancel': 'cancelled', 'back_to_draft': 'draft'}
    if action in actions:
        invoice.status = actions[action]
        invoice.save(update_fields=['status'])
        messages.success(request, f'Facture marquée « {invoice.get_status_display()} ».')
    return redirect('invoices:detail', pk=pk)


@login_required
def invoice_pdf(request, pk):
    invoice = get_object_or_404(Invoice.objects.prefetch_related('items', 'payments'), pk=pk)
    context = {'doc': invoice, 'company': CompanySettings.get(), 'title': 'Facture', 'payments': invoice.payments.all()}
    return render_pdf(request, 'docs/pdf.html', context, f'{invoice.number}.pdf')
