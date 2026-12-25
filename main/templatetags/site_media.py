from django import template
from django.templatetags.static import static

register = template.Library()


@register.simple_tag
def pole_image(slug, suffix):
    """The published name depends on the whole file name, so it cannot be put together in the page."""
    return static(f'images/web/pole-{slug}{suffix}')
