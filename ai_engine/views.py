from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.mixins import LoginRequiredMixin
from django.views.generic import ListView, DetailView, CreateView, UpdateView, DeleteView
from django.urls import reverse_lazy
from django.contrib import messages
from django.utils import timezone

from .models import PredictionModel, AIAnalysis, RiskAlert


class PredictionModelListView(LoginRequiredMixin, ListView):
    """List all AI prediction models"""
    model = PredictionModel
    template_name = 'ai_engine/model_list.html'
    context_object_name = 'models'
    paginate_by = 20

    def get_queryset(self):
        queryset = PredictionModel.objects.all()
        model_type = self.request.GET.get('type')
        if model_type:
            queryset = queryset.filter(model_type=model_type)
        return queryset.order_by('-created_at')

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['model_types'] = PredictionModel.MODEL_TYPE
        context['create_url'] = reverse_lazy('ai_engine:model_create')
        return context


class PredictionModelDetailView(LoginRequiredMixin, DetailView):
    """Display AI model details with analyses"""
    model = PredictionModel
    template_name = 'ai_engine/model_detail.html'
    context_object_name = 'model'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['analyses'] = self.object.analyses.all().order_by('-created_at')[:10]
        context['edit_url'] = reverse_lazy('ai_engine:model_edit', kwargs={'pk': self.object.pk})
        return context


class PredictionModelCreateView(LoginRequiredMixin, CreateView):
    """Create a new prediction model"""
    model = PredictionModel
    template_name = 'ai_engine/model_form.html'
    fields = ['name', 'model_type', 'description', 'version', 'is_active', 'accuracy']

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['page_title'] = 'Nouveau modèle IA'
        return context

    def form_valid(self, form):
        messages.success(self.request, 'Modèle IA créé avec succès.')
        return super().form_valid(form)

    def get_success_url(self):
        return reverse_lazy('ai_engine:model_detail', kwargs={'pk': self.object.pk})


class PredictionModelUpdateView(LoginRequiredMixin, UpdateView):
    """Update a prediction model"""
    model = PredictionModel
    template_name = 'ai_engine/model_form.html'
    fields = ['name', 'model_type', 'description', 'version', 'is_active', 'accuracy']

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['page_title'] = f'Modifier {self.object.name}'
        return context

    def form_valid(self, form):
        messages.success(self.request, 'Modèle IA mis à jour avec succès.')
        return super().form_valid(form)

    def get_success_url(self):
        return reverse_lazy('ai_engine:model_detail', kwargs={'pk': self.object.pk})


class PredictionModelDeleteView(LoginRequiredMixin, DeleteView):
    """Delete a prediction model"""
    model = PredictionModel
    template_name = 'ai_engine/confirm_delete.html'
    context_object_name = 'model'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['cancel_url'] = reverse_lazy('ai_engine:model_list')
        return context

    def get_success_url(self):
        return reverse_lazy('ai_engine:model_list')

    def delete(self, request, *args, **kwargs):
        messages.success(request, 'Modèle IA supprimé avec succès.')
        return super().delete(request, *args, **kwargs)


# ============================================================================
# Risk Alert Views
# ============================================================================

class RiskAlertListView(LoginRequiredMixin, ListView):
    """List all risk alerts"""
    model = RiskAlert
    template_name = 'ai_engine/risk_list.html'
    context_object_name = 'alerts'
    paginate_by = 20

    def get_queryset(self):
        queryset = RiskAlert.objects.select_related('project', 'client', 'detected_by_model')

        severity = self.request.GET.get('severity')
        if severity:
            queryset = queryset.filter(severity=severity)

        is_resolved = self.request.GET.get('resolved')
        if is_resolved is not None:
            queryset = queryset.filter(is_resolved=is_resolved == 'true')

        return queryset.order_by('-created_at')

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['severity_choices'] = RiskAlert.SEVERITY_CHOICES
        context['unresolved_count'] = RiskAlert.objects.filter(is_resolved=False).count()
        context['create_url'] = reverse_lazy('ai_engine:model_create')
        return context


class RiskAlertDetailView(LoginRequiredMixin, DetailView):
    """Display risk alert details"""
    model = RiskAlert
    template_name = 'ai_engine/risk_detail.html'
    context_object_name = 'alert'


class RiskAlertResolveView(LoginRequiredMixin, UpdateView):
    """Resolve a risk alert"""
    model = RiskAlert
    template_name = 'ai_engine/risk_resolve.html'
    context_object_name = 'alert'
    fields = ['resolution_notes']

    def form_valid(self, form):
        form.instance.is_resolved = True
        form.instance.resolved_at = timezone.now()
        form.instance.resolved_by = self.request.user
        messages.success(self.request, 'Alerte résolue avec succès.')
        return super().form_valid(form)

    def get_success_url(self):
        return reverse_lazy('ai_engine:alert_list')
