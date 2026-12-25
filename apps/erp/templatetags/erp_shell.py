from django import template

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
