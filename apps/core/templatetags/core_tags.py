from django import template
from django.utils.html import format_html

from ..permissions import has_permission

register = template.Library()

STATUS_COLORS = {
    'draft': 'secondary',
    'sent': 'info',
    'accepted': 'success',
    'refused': 'danger',
    'expired': 'warning',
    'cancelled': 'dark',
    'converted': 'primary',
    'pending': 'info',
    'validated': 'primary',
    'in_production': 'warning',
    'quality_control': 'warning',
    'ready': 'primary',
    'delivered': 'success',
    'completed': 'success',
    'planned': 'info',
    'in_transit': 'warning',
    'confirmed': 'success',
    'paid': 'success',
    'in': 'success',
    'out': 'danger',
    'adjustment': 'warning',
    'low': 'danger',
    'medium': 'warning',
    'high': 'primary',
    'urgent': 'danger',
    'cash': 'success',
    'mobile_money': 'info',
    'bank': 'primary',
    'pending_delivery': 'info',
}


@register.simple_tag
def status_badge(status):
    color = STATUS_COLORS.get(status, 'secondary')
    label = str(status).replace('_', ' ').capitalize()
    return format_html(
        '<span class="badge rounded-pill text-bg-{color}">{label}</span>',
        color=color, label=label,
    )


@register.simple_tag
def priority_badge(priority):
    colors = {'low': 'success', 'medium': 'warning', 'high': 'primary', 'urgent': 'danger'}
    return format_html(
        '<span class="badge rounded-pill text-bg-{color}">{label}</span>',
        color=colors.get(priority, 'secondary'),
        label=priority.capitalize() if priority else '—',
    )


@register.filter
def currency(value):
    try:
        return f'{float(value):,.2f}'
    except (TypeError, ValueError):
        return '0.00'


@register.simple_tag
def check_perm(user, code):
    return has_permission(user, code)


@register.filter
def get_item(mapping, key):
    return mapping.get(key)
