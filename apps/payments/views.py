from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.auth.mixins import LoginRequiredMixin
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse_lazy
from django.views.generic import CreateView, DeleteView, DetailView, ListView

from apps.core.models import AuditLog
from apps.core.pdf import render_pdf
from apps.settings.models import CompanySettings

from .forms import PaymentForm
from .models import Payment


class PaymentListView(LoginRequiredMixin, ListView):
    model = Payment
    template_name = 'payments/list.html'
    context_object_name = 'payments'
    paginate_by = 25

    def get_queryset(self):
        qs = Payment.objects.select_related('invoice', 'customer')
        method = self.request.GET.get('method', '').strip()
        if method:
            qs = qs.filter(method=method)
        q = self.request.GET.get('q', '').strip()
        if q:
            qs = qs.filter(number__icontains=q) | qs.filter(invoice__number__icontains=q) | qs.filter(
                customer__name__icontains=q
            )
        return qs

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx['methods'] = Payment.METHOD_CHOICES
        ctx['method_value'] = self.request.GET.get('method', '')
        ctx['search_term'] = self.request.GET.get('q', '').strip()
        return ctx


class PaymentCreateView(LoginRequiredMixin, CreateView):
    model = Payment
    form_class = PaymentForm
    template_name = 'payments/form.html'
    success_url = reverse_lazy('payments:list')

    def get(self, request, *args, **kwargs):
        self.object = None
        initial = {}
        if request.GET.get('invoice'):
            from apps.invoices.models import Invoice
            inv = Invoice.objects.filter(pk=request.GET.get('invoice')).first()
            if inv:
                initial = {'invoice': inv, 'customer': inv.customer}
        form = PaymentForm(initial=initial)
        return self.render_to_response(self.get_context_data(form=form))

    def post(self, request, *args, **kwargs):
        self.object = None
        form = PaymentForm(request.POST)
        if form.is_valid():
            return self.form_valid(form)
        return self.render_to_response(self.get_context_data(form=form))

    def form_valid(self, form):
        form.instance.received_by = self.request.user
        form.instance.customer = form.instance.invoice.customer
        self.object = form.save()
        if self.object.invoice.is_paid:
            self.object.invoice.status = 'paid'
            self.object.invoice.save(update_fields=['status'])
            order = self.object.invoice.order
            if order and order.status == 'draft':
                order.status = 'pending'
                order.save(update_fields=['status'])
        AuditLog.objects.create(
            user=self.request.user, action='create', app_label='payments', model_name='Payment',
            object_id=self.object.pk, message=f'Paiement {self.object.number} de {self.object.amount}',
        )
        messages.success(self.request, f'Paiement {self.object.number} enregistré.')
        return redirect('payments:detail', pk=self.object.pk)


class PaymentDetailView(LoginRequiredMixin, DetailView):
    model = Payment
    template_name = 'payments/detail.html'
    context_object_name = 'payment'


class PaymentDeleteView(LoginRequiredMixin, DeleteView):
    model = Payment
    template_name = 'payments/confirm_delete.html'
    success_url = reverse_lazy('payments:list')
    context_object_name = 'payment'


@login_required
def payment_receipt(request, pk):
    payment = get_object_or_404(Payment.objects.select_related('invoice', 'customer'), pk=pk)
    context = {'doc': payment, 'company': CompanySettings.get()}
    return render_pdf(request, 'payments/receipt.html', context, f'{payment.number}.pdf')
