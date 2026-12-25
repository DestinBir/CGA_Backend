from django import template

register = template.Library()


@register.simple_tag(takes_context=True)
def page_url(context, page_number):
    """Link to another page of a list while keeping its filters and search."""
    request = context.get('request')
    params = request.GET.copy() if request else {}
    if request:
        params['page'] = page_number
        return '?' + params.urlencode()
    return f'?page={page_number}'
