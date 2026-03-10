"""
Custom template tags and filters for bilingual content
"""
from django import template
from main.translation_helpers import get_translated_field

register = template.Library()


@register.filter(name='translate_field')
def translate_field(obj, args):
    """
    Template filter for translating fields.
    
    Usage in template:
        {{ service|translate_field:"name,en" }}
        {{ service|translate_field:"description" }}  # Uses LANGUAGE_CODE from context
    """
    if not args:
        return ''
    
    parts = args.split(',')
    field_name = parts[0].strip()
    language = parts[1].strip() if len(parts) > 1 else 'fr'
    
    return get_translated_field(obj, field_name, language)


@register.simple_tag(takes_context=True)
def trans_field(context, obj, field_name):
    """
    Template tag for automatic translation based on LANGUAGE_CODE.
    
    Usage in template:
        {% trans_field service 'name' %}
        {% trans_field testimonial 'testimonial' %}
    """
    language = context.get('LANGUAGE_CODE', 'fr')
    return get_translated_field(obj, field_name, language)
