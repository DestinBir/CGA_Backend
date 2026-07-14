from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.mixins import LoginRequiredMixin
from django.views.generic import ListView, DetailView, CreateView, UpdateView, DeleteView
from django.urls import reverse_lazy
from django.contrib import messages
from django.db.models import Q, Sum

from .models import Client, ClientDocument

# CRM access requires admin, direction, project_manager, finance, or marketing roles
CRM_ROLES = ('admin', 'direction', 'project_manager', 'finance', 'marketing')


class CRMAccessMixin(LoginRequiredMixin):
    """Restrict access to CRM-eligible roles."""
    def dispatch(self, request, *args, **kwargs):
        if not request.user.is_authenticated:
            return self.handle_no_permission()
        if request.user.role not in CRM_ROLES:
            messages.error(request, "Accès réservé aux rôles CRM, pilotage, finance ou marketing.")
            return redirect('dashboard:home')
        return super().dispatch(request, *args, **kwargs)


class ClientListView(CRMAccessMixin, ListView):
    """List all clients with filtering"""
    model = Client
    template_name = 'clients/client_list.html'
    context_object_name = 'clients'
    paginate_by = 20

    def get_queryset(self):
        queryset = Client.objects.all()

        status = self.request.GET.get('status')
        if status:
            queryset = queryset.filter(status=status)

        client_type = self.request.GET.get('type')
        if client_type:
            queryset = queryset.filter(client_type=client_type)

        search = self.request.GET.get('search')
        if search:
            queryset = queryset.filter(
                Q(name__icontains=search) |
                Q(email__icontains=search) |
                Q(contact_person__icontains=search) |
                Q(customer_code__icontains=search)
            )

        return queryset.order_by('-created_at')

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['statuses'] = Client.CLIENT_STATUS
        context['client_types'] = Client.CLIENT_TYPE
        context['current_status'] = self.request.GET.get('status', '')
        context['create_url'] = reverse_lazy('clients:create')
        return context


class ClientDetailView(CRMAccessMixin, DetailView):
    """Display client details with related data"""
    model = Client
    template_name = 'clients/client_detail.html'
    context_object_name = 'client'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['projects'] = self.object.projects.all().order_by('-created_at')[:5]
        context['invoices'] = self.object.invoices.all().order_by('-issue_date')[:5]
        context['payments'] = self.object.payments.all().order_by('-payment_date')[:5]
        context['documents'] = self.object.documents.all().order_by('-uploaded_at')
        context['outstanding_balance'] = self.object.outstanding_balance
        context['edit_url'] = reverse_lazy('clients:edit', kwargs={'pk': self.object.pk})
        return context


class ClientCreateView(CRMAccessMixin, CreateView):
    """Create a new client"""
    model = Client
    template_name = 'clients/client_form.html'
    fields = ['name', 'client_type', 'industry', 'source', 'tax_identification_number',
              'email', 'phone', 'address', 'city', 'country', 'website',
              'contact_person', 'contact_position', 'status', 'notes']

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['page_title'] = 'Nouveau client'
        return context

    def form_valid(self, form):
        form.instance.created_by = self.request.user
        messages.success(self.request, 'Client créé avec succès.')
        return super().form_valid(form)

    def get_success_url(self):
        return reverse_lazy('clients:detail', kwargs={'pk': self.object.pk})


class ClientUpdateView(CRMAccessMixin, UpdateView):
    """Update a client"""
    model = Client
    template_name = 'clients/client_form.html'
    fields = ['name', 'client_type', 'industry', 'source', 'tax_identification_number',
              'email', 'phone', 'address', 'city', 'country', 'website',
              'contact_person', 'contact_position', 'status', 'notes']

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['page_title'] = f'Modifier {self.object.name}'
        return context

    def form_valid(self, form):
        messages.success(self.request, 'Client mis à jour avec succès.')
        return super().form_valid(form)

    def get_success_url(self):
        return reverse_lazy('clients:detail', kwargs={'pk': self.object.pk})


class ClientDeleteView(CRMAccessMixin, DeleteView):
    """Delete a client"""
    model = Client
    template_name = 'clients/confirm_delete.html'
    context_object_name = 'client'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['cancel_url'] = reverse_lazy('clients:detail', kwargs={'pk': self.object.pk})
        return context

    def get_success_url(self):
        return reverse_lazy('clients:list')

    def delete(self, request, *args, **kwargs):
        messages.success(request, 'Client supprimé avec succès.')
        return super().delete(request, *args, **kwargs)


# ============================================================================
# Client Document Views
# ============================================================================

class ClientDocumentCreateView(CRMAccessMixin, CreateView):
    """Upload a document for a client"""
    model = ClientDocument
    template_name = 'clients/document_form.html'
    fields = ['title', 'document']

    def form_valid(self, form):
        form.instance.client = get_object_or_404(Client, pk=self.kwargs['client_pk'])
        form.instance.uploaded_by = self.request.user
        messages.success(self.request, 'Document uploadé avec succès.')
        return super().form_valid(form)

    def get_success_url(self):
        return reverse_lazy('clients:detail', kwargs={'pk': self.kwargs['client_pk']})


class ClientDocumentDeleteView(CRMAccessMixin, DeleteView):
    """Delete a client document"""
    model = ClientDocument
    template_name = 'clients/confirm_delete.html'
    context_object_name = 'document'

    def get_success_url(self):
        return reverse_lazy('clients:detail', kwargs={'pk': self.object.client.pk})

    def delete(self, request, *args, **kwargs):
        messages.success(request, 'Document supprimé avec succès.')
        return super().delete(request, *args, **kwargs)
