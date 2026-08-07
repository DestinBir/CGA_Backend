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

from .forms import OrderFileForm, OrderForm, OrderItemFormSet
from .models import Order, OrderFile, OrderItem


class OrderListView(LoginRequiredMixin, ListView):
    model = Order
    template_name = 'orders/list.html'
    context_object_name = 'orders'
    paginate_by = 20

    def get_queryset(self):
        qs = Order.objects.select_related('customer')
        status = self.request.GET.get('status', '').strip()
        if status:
            qs = qs.filter(status=status)
        priority = self.request.GET.get('priority', '').strip()
        if priority:
            qs = qs.filter(priority=priority)
        q = self.request.GET.get('q', '').strip()
        if q:
            qs = qs.filter(number__icontains=q) | qs.filter(customer__name__icontains=q) | qs.filter(
                customer__company__icontains=q
            )
        return qs

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx['statuses'] = Order.STATUS_CHOICES
        ctx['priorities'] = Order.PRIORITY_CHOICES
        ctx['status_value'] = self.request.GET.get('status', '')
        ctx['priority_value'] = self.request.GET.get('priority', '')
        ctx['search_term'] = self.request.GET.get('q', '').strip()
        return ctx


class OrderCreateView(LoginRequiredMixin, CreateView):
    model = Order
    form_class = OrderForm
    template_name = 'orders/form.html'

    def get(self, request, *args, **kwargs):
        self.object = None
        initial = {}
        if request.GET.get('proforma'):
            from apps.proformas.models import Proforma
            p = Proforma.objects.filter(pk=request.GET.get('proforma')).first()
            if p:
                initial = {'customer': p.customer}
        form = OrderForm(initial=initial)
        return self.render_to_response(self.get_context_data(form=form, formset=OrderItemFormSet(prefix="items")))

    def post(self, request, *args, **kwargs):
        self.object = None
        form = OrderForm(request.POST)
        formset = OrderItemFormSet(request.POST, prefix="items")
        if form.is_valid() and formset.is_valid():
            order = form.save(commit=False)
            order.created_by = request.user
            order.save()
            formset.instance = order
            formset.save()
            AuditLog.objects.create(
                user=request.user, action='create', app_label='orders', model_name='Order',
                object_id=order.pk, message=f'Commande créée : {order.number}',
            )
            messages.success(request, f'Commande {order.number} créée.')
            return redirect('orders:detail', pk=order.pk)
        return self.render_to_response(self.get_context_data(form=form, formset=formset))

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx['title'] = 'Nouvelle commande'
        return ctx


class OrderUpdateView(LoginRequiredMixin, UpdateView):
    model = Order
    form_class = OrderForm
    template_name = 'orders/form.html'
    context_object_name = 'order'

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        if self.request.POST:
            ctx['formset'] = OrderItemFormSet(self.request.POST, prefix="items", instance=self.object)
        else:
            ctx['formset'] = OrderItemFormSet(instance=self.object, prefix="items")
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
        messages.success(self.request, 'Commande mise à jour.')
        return HttpResponseRedirect(self.get_success_url())

    def get_success_url(self):
        return reverse('orders:detail', kwargs={'pk': self.object.pk})


class OrderDetailView(LoginRequiredMixin, DetailView):
    model = Order
    template_name = 'orders/detail.html'
    context_object_name = 'order'

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx['file_form'] = OrderFileForm()
        ctx['steps'] = self.object.production_steps.all()
        ctx['invoice'] = self.object.invoices.first()
        ctx['deliveries'] = self.object.deliveries.all()
        return ctx


class OrderDeleteView(LoginRequiredMixin, DeleteView):
    model = Order
    template_name = 'orders/confirm_delete.html'
    success_url = reverse_lazy('orders:list')
    context_object_name = 'order'


@login_required
def order_add_file(request, pk):
    order = get_object_or_404(Order, pk=pk)
    if request.method == 'POST':
        form = OrderFileForm(request.POST, request.FILES)
        if form.is_valid():
            form.instance.order = order
            form.save()
            messages.success(request, 'Fichier ajouté.')
    return redirect('orders:detail', pk=pk)


@login_required
def order_action(request, pk, action):
    order = get_object_or_404(Order, pk=pk)
    next_status = {
        'validate': 'validated',
        'to_production': 'in_production',
        'to_qc': 'quality_control',
        'mark_ready': 'ready',
        'mark_delivered': 'delivered',
        'complete': 'completed',
        'cancel': 'cancelled',
        'back_to_pending': 'pending',
        'back_to_draft': 'draft',
    }
    if action in next_status:
        order.status = next_status[action]
        order.save(update_fields=['status'])
        if order.status == 'in_production':
            from apps.production.models import ProductionStep
            from apps.production.services import create_default_steps
            create_default_steps(order, request.user)
        AuditLog.objects.create(
            user=request.user, action='update', app_label='orders', model_name='Order',
            object_id=order.pk, message=f'Commande {order.number} -> {order.get_status_display()}',
        )
        messages.success(request, f'Commande marquée « {order.get_status_display()} ».')
    return redirect('orders:detail', pk=pk)


@login_required
def order_create_invoice(request, pk):
    order = get_object_or_404(Order, pk=pk)
    from apps.invoices.models import Invoice, InvoiceItem

    invoice = Invoice.objects.create(
        customer=order.customer,
        order=order,
        status='draft',
        discount=order.discount,
        notes=order.notes,
        created_by=request.user,
    )
    for item in order.items.all():
        InvoiceItem.objects.create(
            invoice=invoice, description=item.description, quantity=item.quantity, unit_price=item.unit_price
        )
    AuditLog.objects.create(
        user=request.user, action='action', app_label='orders', model_name='Order',
        object_id=order.pk, message=f'Facture {invoice.number} créée depuis la commande {order.number}',
    )
    messages.success(request, f'Facture {invoice.number} créée.')
    return redirect('invoices:detail', pk=invoice.pk)


@login_required
def order_duplicate(request, pk):
    order = get_object_or_404(Order, pk=pk)
    copy = Order.objects.get(pk=pk)
    copy.pk = None
    copy.number = ''
    copy.status = 'draft'
    copy.created_by = request.user
    copy.save()
    for item in order.items.all():
        OrderItem.objects.create(
            order=copy, description=item.description, quantity=item.quantity, unit_price=item.unit_price
        )
    for f in order.files.all():
        OrderFile.objects.create(order=copy, file=f.file, name=f.name)
    messages.success(request, f'Commande dupliquée : {copy.number}')
    return redirect('orders:detail', pk=copy.pk)


@login_required
def order_pdf(request, pk):
    order = get_object_or_404(Order.objects.prefetch_related('items'), pk=pk)
    context = {'doc': order, 'company': CompanySettings.get(), 'title': 'Commande'}
    return render_pdf(request, 'docs/pdf.html', context, f'{order.number}.pdf')
