from django import template
from django.utils.html import format_html
from django.utils.safestring import mark_safe
from django.utils.text import Truncator

from ..resource import by_model

register = template.Library()


@register.filter
def money(value):
    """12 345,60 — thin, locale-independent formatting for amounts."""
    if value in (None, ''):
        return '—'
    return f'{value:,.2f}'.replace(',', '\u202f').replace('.', ',')


@register.simple_tag(takes_context=True)
def render_cell(context, item, resource=None, obj=None):
    value, kind = item.value, item.kind
    if value is None or value == '':
        return mark_safe('<span class="text-slate-400">—</span>')
    if kind == 'badge':
        return format_html('<span class="badge badge-{}">{}</span>', item.tone, value)
    if kind == 'bool':
        return format_html('<i class="fas {}" aria-hidden="true"></i><span class="sr-only">{}</span>',
                           'fa-circle-check text-emerald-500' if value else 'fa-circle-minus text-slate-300',
                           'Oui' if value else 'Non')
    if kind == 'money':
        return format_html('<span class="tabular-nums">{}</span>', money(value))
    if kind == 'date':
        return format_html('<time datetime="{}">{}</time>', value.isoformat(), value.strftime('%d/%m/%Y'))
    if kind == 'datetime':
        from django.utils import timezone
        local = timezone.localtime(value)
        return format_html('<time datetime="{}">{}</time>', value.isoformat(), local.strftime('%d/%m/%Y %H:%M'))
    if kind == 'url' and str(value).startswith(('http://', 'https://')):
        return format_html('<a href="{}" target="_blank" rel="noopener noreferrer" class="link">{}</a>', value,
                           Truncator(value).chars(48))
    if kind == 'file' and resource is not None and obj is not None:
        return format_html('<a href="{}" class="link"><i class="fas fa-paperclip" aria-hidden="true"></i> {}</a>',
                           resource.url('file', obj.pk, item.name), str(value).rsplit('/', 1)[-1])
    if kind == 'link':
        related = by_model.get(type(value))
        request = context.get('request')
        if related and request and related.is_reachable(request.user):
            return format_html('<a href="{}" class="link">{}</a>', related.url('detail', value.pk), value)
    return format_html('{}', Truncator(value).chars(90) if kind != 'long' else value)


@register.filter
def is_number(value):
    from decimal import Decimal
    return isinstance(value, (int, float, Decimal)) and not isinstance(value, bool)


@register.filter
def report_value(value):
    """Figures the French way: 12 345,60."""
    import datetime
    from decimal import Decimal
    if value is None:
        return '—'
    if isinstance(value, (Decimal, float)):
        return f'{value:,.2f}'.replace(',', '\u202f').replace('.', ',')
    if isinstance(value, int) and not isinstance(value, bool):
        return f'{value:,}'.replace(',', '\u202f')
    if isinstance(value, datetime.datetime):
        return value.strftime('%d/%m/%Y %H:%M')
    if isinstance(value, datetime.date):
        return value.strftime('%d/%m/%Y')
    return value


@register.filter
def chart_data(chart, index):
    from django.utils.html import json_script
    return json_script(chart, f'chart-{index}')
