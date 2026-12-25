from django import template
from django.utils.safestring import mark_safe

from apps.core.utils.html import clean_email, clean_page

register = template.Library()


@register.filter
def page_html(value):
    """HTML written by an editor, without scripts, forms or styles."""
    return mark_safe(clean_page(value))


@register.filter
def email_html(value):
    return mark_safe(clean_email(value))


@register.filter
def initials(value):
    parts = str(value or '').split()
    return ''.join(part[0] for part in parts if part)[:3].upper()


@register.filter
def get_item(mapping, key):
    try:
        return mapping[key]
    except (KeyError, TypeError):
        return None
