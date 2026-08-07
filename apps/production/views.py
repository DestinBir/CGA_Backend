from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render

from apps.core.models import AuditLog
from apps.orders.models import Order

from .forms import ProductionStepForm
from .models import ProductionStep
from .services import active_production_orders


@login_required
def production_board(request):
    orders = active_production_orders().select_related('customer').prefetch_related('production_steps')
    return render(request, 'production/board.html', {'orders': orders})


@login_required
def order_production(request, order_id):
    order = get_object_or_404(Order, pk=order_id)
    steps = order.production_steps.all()
    return render(request, 'production/order_detail.html', {'order': order, 'steps': steps})


@login_required
def step_create(request, order_id):
    order = get_object_or_404(Order, pk=order_id)
    form = ProductionStepForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        step = form.save(commit=False)
        step.order = order
        step.save()
        messages.success(request, 'Étape ajoutée.')
        return redirect('production:order', order_id=order.pk)
    return render(request, 'production/step_form.html', {'form': form, 'order': order, 'title': 'Nouvelle étape'})


@login_required
def step_update(request, pk):
    step = get_object_or_404(ProductionStep, pk=pk)
    form = ProductionStepForm(request.POST or None, instance=step)
    if request.method == 'POST' and form.is_valid():
        form.save()
        messages.success(request, 'Étape mise à jour.')
        return redirect('production:order', order_id=step.order.pk)
    return render(request, 'production/step_form.html', {'form': form, 'order': step.order, 'title': 'Modifier l’étape'})


@login_required
def step_start(request, pk):
    step = get_object_or_404(ProductionStep, pk=pk)
    step.start(request.user)
    messages.success(request, f'Étape « {step.get_step_type_display()} » démarrée.')
    return redirect('production:order', order_id=step.order.pk)


@login_required
def step_finish(request, pk):
    step = get_object_or_404(ProductionStep, pk=pk)
    step.finish()
    messages.success(request, f'Étape « {step.get_step_type_display()} » terminée.')
    return redirect('production:order', order_id=step.order.pk)
