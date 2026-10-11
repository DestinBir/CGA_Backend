from django.contrib import messages
from django.db.models import Count
from django.shortcuts import redirect
from django.urls import reverse
from django.views import View
from django.views.generic import CreateView, DeleteView, DetailView, ListView, UpdateView

from clients.models import Client
from documents.models import Document
from projects.models import Project

from dashboard.filters import FilterMixin
from dashboard.forms import DocumentForm
from dashboard.views import DashboardAccessMixin, RoleRequiredMixin


class DocumentAccessMixin(RoleRequiredMixin):
    allowed_roles = ('admin', 'direction', 'project_manager', 'finance', 'marketing', 'employee')
    permission_denied_message = "Accès réservé aux membres de l'équipe."


class DocumentListView(DocumentAccessMixin, DashboardAccessMixin, FilterMixin, ListView):
    model = Document
    template_name = 'dashboard/documents/list.html'
    context_object_name = 'documents'
    paginate_by = 20
    search_fields = ['title', 'description', 'tags', 'client__name', 'project__name']
    filter_fields = {
        'category': 'category',
        'client': {'filter_key': 'client_id', 'coerce': 'int'},
        'project': {'filter_key': 'project_id', 'coerce': 'int'},
    }

    def get_queryset(self):
        queryset = (
            super().get_queryset()
            .filter(is_archived=False)
            .select_related('client', 'project', 'uploaded_by')
        )
        return queryset

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['page_title'] = 'Documents'
        base = Document.objects.filter(is_archived=False)
        context['total_count'] = base.count()
        context['archived_count'] = Document.objects.filter(is_archived=True).count()
        context['category_stats'] = base.values('category').annotate(count=Count('id')).order_by('-count')
        context['category_choices'] = Document.CATEGORY_CHOICES
        context['clients'] = Client.objects.order_by('name')
        context['projects'] = Project.objects.order_by('-created_at')
        return context


class DocumentArchivedListView(DocumentAccessMixin, DashboardAccessMixin, ListView):
    model = Document
    template_name = 'dashboard/documents/archived.html'
    context_object_name = 'documents'
    paginate_by = 20

    def get_queryset(self):
        return (
            Document.objects.filter(is_archived=True)
            .select_related('client', 'project', 'uploaded_by', 'archived_by')
        )

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['page_title'] = 'Documents archivés'
        context['archived_count'] = Document.objects.filter(is_archived=True).count()
        return context


class DocumentCreateView(DocumentAccessMixin, DashboardAccessMixin, CreateView):
    model = Document
    form_class = DocumentForm
    template_name = 'dashboard/documents/form.html'

    def form_valid(self, form):
        form.instance.uploaded_by = self.request.user
        messages.success(self.request, 'Document téléversé avec succès.')
        return super().form_valid(form)

    def get_success_url(self):
        return reverse('dashboard:document_detail', args=[self.object.pk])

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['page_title'] = 'Nouveau document'
        return context


class DocumentDetailView(DocumentAccessMixin, DashboardAccessMixin, DetailView):
    model = Document
    template_name = 'dashboard/documents/detail.html'
    context_object_name = 'document'

    def get_queryset(self):
        return Document.objects.select_related('client', 'project', 'uploaded_by', 'archived_by')

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['page_title'] = self.object.title
        return context


class DocumentUpdateView(DocumentAccessMixin, DashboardAccessMixin, UpdateView):
    model = Document
    form_class = DocumentForm
    template_name = 'dashboard/documents/form.html'

    def form_valid(self, form):
        messages.success(self.request, 'Document modifié avec succès.')
        return super().form_valid(form)

    def get_success_url(self):
        return reverse('dashboard:document_detail', args=[self.object.pk])

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['page_title'] = f'Modifier — {self.object.title}'
        return context


class DocumentArchiveView(DocumentAccessMixin, DashboardAccessMixin, View):
    def post(self, request, pk):
        document = Document.objects.filter(pk=pk).first()
        if not document:
            messages.error(request, "Document introuvable.")
            return redirect('dashboard:document_list')
        document.archive(user=request.user)
        messages.success(request, f'« {document.title} » a été archivé.')
        return redirect('dashboard:document_list')


class DocumentUnarchiveView(DocumentAccessMixin, DashboardAccessMixin, View):
    def post(self, request, pk):
        document = Document.objects.filter(pk=pk).first()
        if not document:
            messages.error(request, "Document introuvable.")
            return redirect('dashboard:document_archived')
        document.unarchive()
        messages.success(request, f'« {document.title} » a été restauré.')
        return redirect('dashboard:document_detail', pk=document.pk)


class DocumentDeleteView(DocumentAccessMixin, DashboardAccessMixin, DeleteView):
    model = Document
    template_name = 'dashboard/documents/confirm_delete.html'
    success_url = '/dashboard/documents/'

    def form_valid(self, form):
        messages.success(self.request, 'Document supprimé avec succès.')
        return super().form_valid(form)
