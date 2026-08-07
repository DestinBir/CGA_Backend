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

from .forms import ProformaForm, ProformaItemFormSet
from .models import Proforma, ProformaItem


class ProformaListView(LoginRequiredMixin, ListView):
    model = Proforma
    template_name = 'proformas/list.html'
    context_object_name = 'proformas'
    paginate_by = 20

    def get_queryset(self):
        qs = Proforma.objects.select_related('customer')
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
        ctx['statuses'] = Proforma.STATUS_CHOICES
        ctx['status_value'] = self.request.GET.get('status', '')
        ctx['search_term'] = self.request.GET.get('q', '').strip()
        return ctx


class ProformaCreateView(LoginRequiredMixin, CreateView):
    model = Proforma
    form_class = ProformaForm
    template_name = 'proformas/form.html'

    def get(self, request, *args, **kwargs):
        self.object = None
        initial = {}
        if request.GET.get('quotation'):
            from apps.quotations.models import Quotation
            q = Quotation.objects.filter(pk=request.GET.get('quotation')).first()
            if q:
                initial = {'customer': q.customer, 'quotation': q}
        form = ProformaForm(initial=initial)
        return self.render_to_response(self.get_context_data(form=form, formset=ProformaItemFormSet(prefix="items")))

    def post(self, request, *args, **kwargs):
        self.object = None
        form = ProformaForm(request.POST)
        formset = ProformaItemFormSet(request.POST, prefix="items")
        if form.is_valid() and formset.is_valid():
            proforma = form.save(commit=False)
            proforma.created_by = request.user
            proforma.save()
            formset.instance = proforma
            formset.save()
            AuditLog.objects.create(
                user=request.user, action='create', app_label='proformas', model_name='Proforma',
                object_id=proforma.pk, message=f'Proforma créée : {proforma.number}',
            )
            messages.success(request, f'Proforma {proforma.number} créée.')
            return redirect('proformas:detail', pk=proforma.pk)
        return self.render_to_response(self.get_context_data(form=form, formset=formset))

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx['title'] = 'Nouvelle proforma'
        return ctx


class ProformaUpdateView(LoginRequiredMixin, UpdateView):
    model = Proforma
    form_class = ProformaForm
    template_name = 'proformas/form.html'
    context_object_name = 'proforma'

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        if self.request.POST:
            ctx['formset'] = ProformaItemFormSet(self.request.POST, prefix="items", instance=self.object)
        else:
            ctx['formset'] = ProformaItemFormSet(instance=self.object, prefix="items")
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
        messages.success(self.request, 'Proforma mise à jour.')
        return HttpResponseRedirect(self.get_success_url())

    def get_success_url(self):
        return reverse('proformas:detail', kwargs={'pk': self.object.pk})


class ProformaDetailView(LoginRequiredMixin, DetailView):
    model = Proforma
    template_name = 'proformas/detail.html'
    context_object_name = 'proforma'


class ProformaDeleteView(LoginRequiredMixin, DeleteView):
    model = Proforma
    template_name = 'proformas/confirm_delete.html'
    success_url = reverse_lazy('proformas:list')
    context_object_name = 'proforma'


@login_required
def proforma_action(request, pk, action):
    proforma = get_object_or_404(Proforma, pk=pk)
    valid_actions = {
        'send': 'sent',
        'accept': 'accepted',
        'expire': 'expired',
        'cancel': 'cancelled',
        'back_to_draft': 'draft',
    }
    if action in valid_actions:
        proforma.status = valid_actions[action]
        proforma.save(update_fields=['status'])
        messages.success(request, f'Proforma marquée « {proforma.get_status_display()} ».')
    return redirect('proformas:detail', pk=pk)


@login_required
def proforma_create_order(request, pk):
    proforma = get_object_or_404(Proforma, pk=pk)
    from apps.orders.models import Order, OrderItem

    order = Order.objects.create(
        customer=proforma.customer,
        proforma=proforma,
        quotation=proforma.quotation,
        status='pending',
        discount=proforma.discount,
        notes=proforma.notes,
        created_by=request.user,
    )
    for item in proforma.items.all():
        OrderItem.objects.create(
            order=order, description=item.description, quantity=item.quantity, unit_price=item.unit_price
        )
    proforma.status = 'converted'
    proforma.save(update_fields=['status'])
    AuditLog.objects.create(
        user=request.user, action='action', app_label='proformas', model_name='Proforma',
        object_id=proforma.pk, message=f'Proforma {proforma.number} convertie en commande {order.number}',
    )
    messages.success(request, f'Commande {order.number} créée depuis la proforma.')
    return redirect('orders:detail', pk=order.pk)


@login_required
def proforma_convert_invoice(request, pk):
    proforma = get_object_or_404(Proforma, pk=pk)
    from apps.invoices.models import Invoice, InvoiceItem

    invoice = Invoice.objects.create(
        customer=proforma.customer,
        proforma=proforma,
        status='draft',
        discount=proforma.discount,
        notes=proforma.notes,
        created_by=request.user,
    )
    for item in proforma.items.all():
        InvoiceItem.objects.create(
            invoice=invoice, description=item.description, quantity=item.quantity, unit_price=item.unit_price
        )
    proforma.status = 'converted'
    proforma.save(update_fields=['status'])
    messages.success(request, f'Facture {invoice.number} créée depuis la proforma.')
    return redirect('invoices:detail', pk=invoice.pk)


@login_required
def proforma_pdf(request, pk):
    proforma = get_object_or_404(Proforma.objects.prefetch_related('items'), pk=pk)
    context = {'doc': proforma, 'company': CompanySettings.get(), 'title': 'Proforma'}
    return render_pdf(request, 'docs/pdf.html', context, f'{proforma.number}.pdf')
