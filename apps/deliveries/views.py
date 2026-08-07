from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.auth.mixins import LoginRequiredMixin
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse_lazy
from django.views.generic import CreateView, DeleteView, DetailView, ListView, UpdateView

from apps.core.models import AuditLog

from .forms import DeliveryForm
from .models import Delivery


class DeliveryListView(LoginRequiredMixin, ListView):
    model = Delivery
    template_name = 'deliveries/list.html'
    context_object_name = 'deliveries'
    paginate_by = 20

    def get_queryset(self):
        qs = Delivery.objects.select_related('order', 'customer')
        status = self.request.GET.get('status', '').strip()
        if status:
            qs = qs.filter(status=status)
        q = self.request.GET.get('q', '').strip()
        if q:
            qs = qs.filter(number__icontains=q) | qs.filter(order__number__icontains=q) | qs.filter(
                customer__name__icontains=q
            )
        return qs

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx['statuses'] = Delivery.STATUS_CHOICES
        ctx['status_value'] = self.request.GET.get('status', '')
        ctx['search_term'] = self.request.GET.get('q', '').strip()
        return ctx


class DeliveryCreateView(LoginRequiredMixin, CreateView):
    model = Delivery
    form_class = DeliveryForm
    template_name = 'deliveries/form.html'
    success_url = reverse_lazy('deliveries:list')

    def get(self, request, *args, **kwargs):
        self.object = None
        initial = {}
        if request.GET.get('order'):
            from apps.orders.models import Order
            order = Order.objects.filter(pk=request.GET.get('order')).first()
            if order:
                initial = {'order': order, 'customer': order.customer, 'address': order.customer.address}
        form = DeliveryForm(initial=initial)
        return self.render_to_response(self.get_context_data(form=form))

    def post(self, request, *args, **kwargs):
        self.object = None
        form = DeliveryForm(request.POST)
        if form.is_valid():
            return self.form_valid(form)
        return self.render_to_response(self.get_context_data(form=form))

    def form_valid(self, form):
        form.instance.created_by = self.request.user
        self.object = form.save()
        AuditLog.objects.create(
            user=self.request.user, action='create', app_label='deliveries', model_name='Delivery',
            object_id=self.object.pk, message=f'Livraison créée : {self.object.number}',
        )
        messages.success(self.request, f'Livraison {self.object.number} créée.')
        return redirect('deliveries:detail', pk=self.object.pk)


class DeliveryUpdateView(LoginRequiredMixin, UpdateView):
    model = Delivery
    form_class = DeliveryForm
    template_name = 'deliveries/form.html'
    success_url = reverse_lazy('deliveries:list')
    context_object_name = 'delivery'


class DeliveryDetailView(LoginRequiredMixin, DetailView):
    model = Delivery
    template_name = 'deliveries/detail.html'
    context_object_name = 'delivery'


class DeliveryDeleteView(LoginRequiredMixin, DeleteView):
    model = Delivery
    template_name = 'deliveries/confirm_delete.html'
    success_url = reverse_lazy('deliveries:list')
    context_object_name = 'delivery'


@login_required
def delivery_action(request, pk, action):
    delivery = get_object_or_404(Delivery, pk=pk)
    actions = {'start': 'in_transit', 'deliver': 'delivered', 'confirm': 'confirmed', 'back_to_planned': 'planned'}
    if action in actions:
        delivery.status = actions[action]
        if request.method == 'POST' and request.POST.get('signature'):
            delivery.signature = request.POST.get('signature')
        delivery.save(update_fields=['status', 'signature'])
        if delivery.status == 'delivered':
            delivery.order.status = 'delivered'
            delivery.order.save(update_fields=['status'])
        if delivery.status == 'confirmed':
            delivery.order.status = 'completed'
            delivery.order.save(update_fields=['status'])
        messages.success(request, f'Livraison marquée « {delivery.get_status_display()} ».')
    return redirect('deliveries:detail', pk=pk)
