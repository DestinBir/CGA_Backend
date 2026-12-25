from django import template

from apps.dashboard.suggestions import prepare_form, prepare_formset

register = template.Library()


@register.simple_tag(takes_context=True)
def prepare_dashboard_suggestions(context):
    request = context.get('request')
    if not request or not request.user.is_authenticated:
        return ''
    for value in context.flatten().values():
        prepare_form(value, request.user)
        prepare_formset(value, request.user)
    return ''
