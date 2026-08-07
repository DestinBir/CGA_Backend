from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.auth.mixins import LoginRequiredMixin
from django.shortcuts import redirect, render
from django.urls import reverse_lazy
from django.views.generic import CreateView, DeleteView, DetailView, ListView, UpdateView

from apps.core.models import AuditLog

from .forms import InventoryItemForm, StockMovementForm
from .models import CATEGORY_CHOICES, InventoryItem, StockMovement


def apply_movement(item, movement):
    if movement.movement_type == 'in':
        item.quantity += movement.quantity
    elif movement.movement_type == 'out':
        item.quantity = max(item.quantity - movement.quantity, 0)
    item.save()


class InventoryItemListView(LoginRequiredMixin, ListView):
    model = InventoryItem
    template_name = 'inventory/list.html'
    context_object_name = 'items'
    paginate_by = 20

    def get_queryset(self):
        qs = InventoryItem.objects.all()
        category = self.request.GET.get('category', '').strip()
        if category:
            qs = qs.filter(category=category)
        q = self.request.GET.get('q', '').strip()
        if q:
            qs = qs.filter(name__icontains=q) | qs.filter(sku__icontains=q)
        return qs

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx['categories'] = CATEGORY_CHOICES
        ctx['category_value'] = self.request.GET.get('category', '')
        ctx['search_term'] = self.request.GET.get('q', '').strip()
        ctx['low_stock'] = [i for i in InventoryItem.objects.all() if i.is_low]
        return ctx


class InventoryItemCreateView(LoginRequiredMixin, CreateView):
    model = InventoryItem
    form_class = InventoryItemForm
    template_name = 'inventory/form.html'
    success_url = reverse_lazy('inventory:list')

    def form_valid(self, form):
        response = super().form_valid(form)
        messages.success(self.request, 'Article ajouté au stock.')
        return response


class InventoryItemUpdateView(LoginRequiredMixin, UpdateView):
    model = InventoryItem
    form_class = InventoryItemForm
    template_name = 'inventory/form.html'
    success_url = reverse_lazy('inventory:list')
    context_object_name = 'item'


class InventoryItemDetailView(LoginRequiredMixin, DetailView):
    model = InventoryItem
    template_name = 'inventory/detail.html'
    context_object_name = 'item'


class InventoryItemDeleteView(LoginRequiredMixin, DeleteView):
    model = InventoryItem
    template_name = 'inventory/confirm_delete.html'
    success_url = reverse_lazy('inventory:list')
    context_object_name = 'item'


class StockMovementListView(LoginRequiredMixin, ListView):
    model = StockMovement
    template_name = 'inventory/movements.html'
    context_object_name = 'movements'
    paginate_by = 25

    def get_queryset(self):
        qs = StockMovement.objects.select_related('item', 'user')
        t = self.request.GET.get('type', '').strip()
        if t:
            qs = qs.filter(movement_type=t)
        return qs

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx['types'] = StockMovement.TYPES
        ctx['type_value'] = self.request.GET.get('type', '')
        return ctx


class StockMovementCreateView(LoginRequiredMixin, CreateView):
    model = StockMovement
    form_class = StockMovementForm
    template_name = 'inventory/movement_form.html'
    success_url = reverse_lazy('inventory:movements')

    def form_valid(self, form):
        form.instance.user = self.request.user
        response = super().form_valid(form)
        apply_movement(self.object.item, self.object)
        AuditLog.objects.create(
            user=self.request.user, action='create', app_label='inventory', model_name='StockMovement',
            object_id=self.object.pk,
            message=f'{self.object.get_movement_type_display()} {self.object.quantity} {self.object.item.name}',
        )
        messages.success(self.request, 'Mouvement de stock enregistré.')
        return response
