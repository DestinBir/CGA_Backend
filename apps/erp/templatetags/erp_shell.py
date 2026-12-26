from django import template

from apps.notifications import webpush

from ..views import menu_for

register = template.Library()


@register.inclusion_tag('erp/_sidebar.html', takes_context=True)
def erp_menu(context):
    request = context.get('request')
    user = getattr(request, 'user', None)
    if user is None or not user.is_authenticated:
        return {'menu': []}
    if not hasattr(request, '_erp_menu'):
        request._erp_menu = menu_for(user)
    return {'menu': request._erp_menu, 'path': request.path}


@register.simple_tag(takes_context=True)
def push_settings(context):
    """What static/js/push.js needs, or None when alerts are not configured."""
    request = context.get('request')
    user = getattr(request, 'user', None)
    if user is None or not user.is_authenticated or not webpush.enabled():
        return None
    return {'key': webpush.public_key(), 'user': user.pk, 'synced': request.session.get('push_device') or ''}
