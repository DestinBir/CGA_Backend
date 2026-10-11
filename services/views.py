from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.mixins import LoginRequiredMixin
from django.views.generic import ListView, DetailView, CreateView, UpdateView, DeleteView
from django.urls import reverse_lazy
from django.contrib import messages

from .models import Service, ServiceFeature, ServiceCarousel

# Service management is restricted to project, marketing, direction and admin roles.
SERVICE_ROLES = ('admin', 'direction', 'project_manager', 'marketing')


class ServiceAccessMixin(LoginRequiredMixin):
    """Restrict access to service-eligible roles."""

    def dispatch(self, request, *args, **kwargs):
        if not request.user.is_authenticated:
            return self.handle_no_permission()
        if request.user.role not in SERVICE_ROLES:
            messages.error(request, "Accès réservé aux rôles projet, marketing, direction ou administration.")
            return redirect('dashboard:home')
        return super().dispatch(request, *args, **kwargs)


class ServiceListView(ServiceAccessMixin, ListView):
    """List all services"""
    model = Service
    template_name = 'services/service_list.html'
    context_object_name = 'services'
    paginate_by = 20

    def get_queryset(self):
        queryset = Service.objects.all()

        category = self.request.GET.get('category')
        if category:
            queryset = queryset.filter(category=category)

        is_active = self.request.GET.get('active')
        if is_active is not None:
            queryset = queryset.filter(is_active=is_active == 'true')

        return queryset.order_by('order', 'name')

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['categories'] = Service.SERVICE_CATEGORIES
        context['create_url'] = reverse_lazy('services:create')
        return context


class ServiceDetailView(ServiceAccessMixin, DetailView):
    """Display service details"""
    model = Service
    template_name = 'services/service_detail.html'
    context_object_name = 'service'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['features'] = self.object.features.all().order_by('order')
        context['carousel_images'] = self.object.carousel_images.filter(is_active=True).order_by('order')
        context['edit_url'] = reverse_lazy('services:edit', kwargs={'pk': self.object.pk})
        return context


class ServiceCreateView(ServiceAccessMixin, CreateView):
    """Create a new service"""
    model = Service
    template_name = 'services/service_form.html'
    fields = ['name', 'slug', 'category', 'description', 'icon', 'image',
              'base_price', 'is_active', 'order']

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['page_title'] = 'Nouveau service'
        return context

    def form_valid(self, form):
        messages.success(self.request, 'Service créé avec succès.')
        return super().form_valid(form)

    def get_success_url(self):
        return reverse_lazy('services:detail', kwargs={'pk': self.object.pk})


class ServiceUpdateView(ServiceAccessMixin, UpdateView):
    """Update a service"""
    model = Service
    template_name = 'services/service_form.html'
    fields = ['name', 'slug', 'category', 'description', 'icon', 'image',
              'base_price', 'is_active', 'order']

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['page_title'] = f'Modifier {self.object.name}'
        return context

    def form_valid(self, form):
        messages.success(self.request, 'Service mis à jour avec succès.')
        return super().form_valid(form)

    def get_success_url(self):
        return reverse_lazy('services:detail', kwargs={'pk': self.object.pk})


class ServiceDeleteView(ServiceAccessMixin, DeleteView):
    """Delete a service"""
    model = Service
    template_name = 'services/confirm_delete.html'
    context_object_name = 'service'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['cancel_url'] = reverse_lazy('services:detail', kwargs={'pk': self.object.pk})
        return context

    def get_success_url(self):
        return reverse_lazy('services:list')

    def delete(self, request, *args, **kwargs):
        messages.success(request, 'Service supprimé avec succès.')
        return super().delete(request, *args, **kwargs)


# ============================================================================
# Service Feature Views
# ============================================================================

class ServiceFeatureCreateView(ServiceAccessMixin, CreateView):
    """Add a feature to a service"""
    model = ServiceFeature
    template_name = 'services/feature_form.html'
    fields = ['feature', 'order']

    def form_valid(self, form):
        form.instance.service = get_object_or_404(Service, pk=self.kwargs['service_pk'])
        messages.success(self.request, 'Caractéristique ajoutée avec succès.')
        return super().form_valid(form)

    def get_success_url(self):
        return reverse_lazy('services:detail', kwargs={'pk': self.kwargs['service_pk']})


class ServiceFeatureDeleteView(ServiceAccessMixin, DeleteView):
    """Delete a service feature"""
    model = ServiceFeature
    template_name = 'services/confirm_delete.html'
    context_object_name = 'feature'

    def get_success_url(self):
        return reverse_lazy('services:detail', kwargs={'pk': self.object.service.pk})

    def delete(self, request, *args, **kwargs):
        messages.success(request, 'Caractéristique supprimée avec succès.')
        return super().delete(request, *args, **kwargs)


# ============================================================================
# Service Carousel Views
# ============================================================================

class ServiceCarouselCreateView(ServiceAccessMixin, CreateView):
    """Add a carousel image to a service"""
    model = ServiceCarousel
    template_name = 'services/carousel_form.html'
    fields = ['image', 'title', 'description', 'link', 'order', 'is_active']

    def form_valid(self, form):
        form.instance.service = get_object_or_404(Service, pk=self.kwargs['service_pk'])
        messages.success(self.request, 'Image carrousel ajoutée avec succès.')
        return super().form_valid(form)

    def get_success_url(self):
        return reverse_lazy('services:detail', kwargs={'pk': self.kwargs['service_pk']})


class ServiceCarouselDeleteView(ServiceAccessMixin, DeleteView):
    """Delete a carousel image"""
    model = ServiceCarousel
    template_name = 'services/confirm_delete.html'
    context_object_name = 'carousel_image'

    def get_success_url(self):
        return reverse_lazy('services:detail', kwargs={'pk': self.object.service.pk})

    def delete(self, request, *args, **kwargs):
        messages.success(request, 'Image carrousel supprimée avec succès.')
        return super().delete(request, *args, **kwargs)
