from apps.orders.models import Order

from .models import ProductionStep, STEP_TYPES


def create_default_steps(order, user=None):
    """Create the standard production steps for an order entering production."""
    if order.production_steps.exists():
        return order.production_steps.all()
    steps = []
    for step_type, label in STEP_TYPES:
        steps.append(
            ProductionStep(order=order, step_type=step_type, operator=user if user else None, status='pending')
        )
    ProductionStep.objects.bulk_create(steps)
    return order.production_steps.all()


def all_steps_done(order):
    steps = order.production_steps.all()
    return bool(steps) and all(s.status == 'done' for s in steps)


def active_production_orders():
    return Order.objects.filter(status__in=['in_production', 'quality_control'])
