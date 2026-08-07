from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.urls import reverse_lazy
from django.views.generic import CreateView, DeleteView, DetailView, ListView, UpdateView

from apps.core.models import AuditLog

from .forms import CustomerForm
from .models import Customer


class CustomerListView(LoginRequiredMixin, ListView):
    model = Customer
    template_name = 'customers/list.html'
    context_object_name = 'customers'
    paginate_by = 20
    search_fields = ['name', 'company', 'phone', 'email']

    def get_queryset(self):
        qs = super().get_queryset()
        q = self.request.GET.get('q', '').strip()
        if q:
            qs = qs.filter(
                name__icontains=q
            ) | qs.filter(company__icontains=q) | qs.filter(phone__icontains=q) | qs.filter(email__icontains=q)
        return qs

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx['search_term'] = self.request.GET.get('q', '').strip()
        return ctx


class CustomerCreateView(LoginRequiredMixin, CreateView):
    model = Customer
    form_class = CustomerForm
    template_name = 'customers/form.html'
    success_url = reverse_lazy('customers:list')

    def form_valid(self, form):
        form.instance.created_by = self.request.user
        response = super().form_valid(form)
        AuditLog.objects.create(
            user=self.request.user, action='create', app_label='customers', model_name='Customer',
            object_id=self.object.pk, message=f'Client créé : {self.object.display_name}',
        )
        messages.success(self.request, 'Client créé.')
        return response


class CustomerUpdateView(LoginRequiredMixin, UpdateView):
    model = Customer
    form_class = CustomerForm
    template_name = 'customers/form.html'
    success_url = reverse_lazy('customers:list')

    def form_valid(self, form):
        response = super().form_valid(form)
        AuditLog.objects.create(
            user=self.request.user, action='update', app_label='customers', model_name='Customer',
            object_id=self.object.pk, message=f'Client modifié : {self.object.display_name}',
        )
        messages.success(self.request, 'Client mis à jour.')
        return response


class CustomerDetailView(LoginRequiredMixin, DetailView):
    model = Customer
    template_name = 'customers/detail.html'
    context_object_name = 'customer'

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx['quotations'] = self.object.quotations.all()[:10]
        ctx['orders'] = self.object.orders.all()[:10]
        ctx['invoices'] = self.object.invoices.all()[:10]
        return ctx


class CustomerDeleteView(LoginRequiredMixin, DeleteView):
    model = Customer
    template_name = 'customers/confirm_delete.html'
    success_url = reverse_lazy('customers:list')
    context_object_name = 'customer'

    def form_valid(self, form):
        messages.success(self.request, 'Client supprimé.')
        return super().form_valid(form)
