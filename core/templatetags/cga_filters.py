from django import template

register = template.Library()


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
