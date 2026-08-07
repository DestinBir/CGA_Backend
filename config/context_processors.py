from apps.settings.models import CompanySettings
from apps.authentication.models import User


def global_context(request):
    user = getattr(request, 'user', None)
    roles = []
    if user and user.is_authenticated:
        roles = list(user.roles.all().values_list('name', flat=True)) if user.pk else []
    return {
        'company': CompanySettings.get(),
        'user_roles': roles,
        'pending_orders': _pending_orders(),
        'low_stock_count': _low_stock_count(),
    }


def _pending_orders():
    try:
        from apps.orders.models import Order
        return Order.objects.filter(status__in=['draft', 'pending', 'validated', 'in_production']).count()
    except Exception:
        return 0


def _low_stock_count():
    try:
        from apps.inventory.models import InventoryItem
        return sum(1 for item in InventoryItem.objects.all() if item.is_low)
    except Exception:
        return 0
