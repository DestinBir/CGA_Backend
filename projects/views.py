from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.mixins import LoginRequiredMixin
from django.views.generic import ListView, DetailView, CreateView, UpdateView, DeleteView
from django.urls import reverse_lazy
from django.contrib import messages
from django.db.models import Q

from .models import Project, ProjectMilestone, ProjectDocument
from core.status import ProjectStatus

# Project management requires admin, direction, or project_manager roles
PROJECT_ROLES = ('admin', 'direction', 'project_manager')


class ProjectAccessMixin(LoginRequiredMixin):
    """Restrict access to project management roles."""
    def dispatch(self, request, *args, **kwargs):
        if not request.user.is_authenticated:
            return self.handle_no_permission()
        if request.user.role not in PROJECT_ROLES:
            messages.error(request, "Accès réservé aux responsables projet, à la direction et aux administrateurs.")
            return redirect('dashboard:home')
        return super().dispatch(request, *args, **kwargs)


class ProjectListView(ProjectAccessMixin, ListView):
    """List all projects with filtering"""
    model = Project
    template_name = 'projects/project_list.html'
    context_object_name = 'projects'
    paginate_by = 20

    def get_queryset(self):
        queryset = Project.objects.select_related('client', 'project_manager', 'service')

        status = self.request.GET.get('status')
        if status:
            queryset = queryset.filter(status=status)

        priority = self.request.GET.get('priority')
        if priority:
            queryset = queryset.filter(priority=priority)

        search = self.request.GET.get('search')
        if search:
            queryset = queryset.filter(
                Q(name__icontains=search) |
                Q(project_code__icontains=search) |
                Q(client__name__icontains=search)
            )

        return queryset.order_by('-created_at')

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['statuses'] = ProjectStatus.choices
        context['current_status'] = self.request.GET.get('status', '')
        context['current_priority'] = self.request.GET.get('priority', '')
        context['create_url'] = reverse_lazy('projects:create')
        context['active_count'] = Project.objects.filter(status=ProjectStatus.ACTIVE).count()
        return context


class ProjectDetailView(ProjectAccessMixin, DetailView):
    """Display project details with milestones and documents"""
    model = Project
    template_name = 'projects/project_detail.html'
    context_object_name = 'project'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['milestones'] = self.object.milestones.all().order_by('due_date')
        context['documents'] = self.object.documents.all().order_by('-uploaded_at')
        context['invoices'] = self.object.invoices.all().order_by('-issue_date')
        context['edit_url'] = reverse_lazy('projects:edit', kwargs={'pk': self.object.pk})
        return context


class ProjectCreateView(ProjectAccessMixin, CreateView):
    """Create a new project"""
    model = Project
    template_name = 'projects/project_form.html'
    fields = ['name', 'client', 'service', 'description', 'budget', 'currency',
              'billing_model', 'contract_reference', 'status', 'priority',
              'start_date', 'deadline', 'project_manager', 'team_members', 'notes']

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['page_title'] = 'Nouveau projet'
        return context

    def form_valid(self, form):
        form.instance.created_by = self.request.user
        messages.success(self.request, 'Projet créé avec succès.')
        return super().form_valid(form)

    def get_success_url(self):
        return reverse_lazy('projects:detail', kwargs={'pk': self.object.pk})


class ProjectUpdateView(ProjectAccessMixin, UpdateView):
    """Update a project"""
    model = Project
    template_name = 'projects/project_form.html'
    fields = ['name', 'client', 'service', 'description', 'budget', 'currency',
              'billing_model', 'contract_reference', 'total_expenses', 'progress_percent',
              'status', 'priority', 'start_date', 'deadline', 'completion_date',
              'project_manager', 'team_members', 'notes']

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['page_title'] = f'Modifier {self.object.name}'
        return context

    def form_valid(self, form):
        messages.success(self.request, 'Projet mis à jour avec succès.')
        return super().form_valid(form)

    def get_success_url(self):
        return reverse_lazy('projects:detail', kwargs={'pk': self.object.pk})


class ProjectDeleteView(ProjectAccessMixin, DeleteView):
    """Delete a project"""
    model = Project
    template_name = 'projects/confirm_delete.html'
    context_object_name = 'project'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['cancel_url'] = reverse_lazy('projects:detail', kwargs={'pk': self.object.pk})
        return context

    def get_success_url(self):
        return reverse_lazy('projects:list')

    def delete(self, request, *args, **kwargs):
        messages.success(request, 'Projet supprimé avec succès.')
        return super().delete(request, *args, **kwargs)


# ============================================================================
# Milestone Views
# ============================================================================

class MilestoneCreateView(ProjectAccessMixin, CreateView):
    """Create a milestone for a project"""
    model = ProjectMilestone
    template_name = 'projects/milestone_form.html'
    fields = ['title', 'description', 'due_date']

    def form_valid(self, form):
        form.instance.project = get_object_or_404(Project, pk=self.kwargs['project_pk'])
        messages.success(self.request, 'Jalon créé avec succès.')
        return super().form_valid(form)

    def get_success_url(self):
        return reverse_lazy('projects:detail', kwargs={'pk': self.kwargs['project_pk']})


class MilestoneUpdateView(ProjectAccessMixin, UpdateView):
    """Update a milestone"""
    model = ProjectMilestone
    template_name = 'projects/milestone_form.html'
    fields = ['title', 'description', 'due_date', 'completed', 'completed_date']

    def form_valid(self, form):
        messages.success(self.request, 'Jalon mis à jour avec succès.')
        return super().form_valid(form)

    def get_success_url(self):
        return reverse_lazy('projects:detail', kwargs={'pk': self.object.project.pk})


class MilestoneDeleteView(ProjectAccessMixin, DeleteView):
    """Delete a milestone"""
    model = ProjectMilestone
    template_name = 'projects/confirm_delete.html'
    context_object_name = 'milestone'

    def get_success_url(self):
        return reverse_lazy('projects:detail', kwargs={'pk': self.object.project.pk})

    def delete(self, request, *args, **kwargs):
        messages.success(request, 'Jalon supprimé avec succès.')
        return super().delete(request, *args, **kwargs)


# ============================================================================
# Document Views
# ============================================================================

class ProjectDocumentCreateView(ProjectAccessMixin, CreateView):
    """Upload a document to a project"""
    model = ProjectDocument
    template_name = 'projects/document_form.html'
    fields = ['title', 'document']

    def form_valid(self, form):
        form.instance.project = get_object_or_404(Project, pk=self.kwargs['project_pk'])
        form.instance.uploaded_by = self.request.user
        messages.success(self.request, 'Document uploadé avec succès.')
        return super().form_valid(form)

    def get_success_url(self):
        return reverse_lazy('projects:detail', kwargs={'pk': self.kwargs['project_pk']})


class ProjectDocumentDeleteView(ProjectAccessMixin, DeleteView):
    """Delete a project document"""
    model = ProjectDocument
    template_name = 'projects/confirm_delete.html'
    context_object_name = 'document'

    def get_success_url(self):
        return reverse_lazy('projects:detail', kwargs={'pk': self.object.project.pk})

    def delete(self, request, *args, **kwargs):
        messages.success(request, 'Document supprimé avec succès.')
        return super().delete(request, *args, **kwargs)
