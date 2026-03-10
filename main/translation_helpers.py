"""
Helper functions for bilingual content management
"""

def get_translated_field(obj, field_name, language='fr'):
    """
    Get the translated version of a field based on language.
    
    Args:
        obj: Model instance
        field_name: Base field name (without _fr or _en suffix)
        language: Language code ('fr' or 'en')
    
    Returns:
        Translated field value or fallback to French if English not available
    
    Example:
        get_translated_field(service, 'name', 'en') -> service.name_en
    """
    if language == 'en':
        en_field = f"{field_name}_en"
        if hasattr(obj, en_field):
            en_value = getattr(obj, en_field, '')
            if en_value:
                return en_value
    
    # Fallback to French
    fr_field = f"{field_name}_fr"
    if hasattr(obj, fr_field):
        return getattr(obj, fr_field, '')
    
    # If no language-specific field exists, try the base field
    return getattr(obj, field_name, '')


def get_field_language(obj, field_name, language='fr'):
    """
    Get field value in specified language with intelligent fallback.
    
    Priority:
    1. Requested language field (field_name_lang)
    2. French field (field_name_fr)
    3. Base field (field_name)
    4. Empty string
    """
    lang_field = f"{field_name}_{language}"
    
    # Try requested language
    if hasattr(obj, lang_field):
        value = getattr(obj, lang_field, '')
        if value:
            return value
    
    # Fallback to French
    if language != 'fr':
        fr_field = f"{field_name}_fr"
        if hasattr(obj, fr_field):
            value = getattr(obj, fr_field, '')
            if value:
                return value
    
    # Try base field
    if hasattr(obj, field_name):
        return getattr(obj, field_name, '')
    
    return ''


class TranslatableFieldMixin:
    """
    Mixin to add to models for easy bilingual field access.
    
    Usage:
        class MyModel(TranslatableFieldMixin, models.Model):
            name_fr = models.CharField(max_length=200)
            name_en = models.CharField(max_length=200)
        
        # In template or view:
        obj.get_field('name', language='en')  # Returns name_en
    """
    
    def get_field(self, field_name, language='fr'):
        """Get translated field value"""
        return get_translated_field(self, field_name, language)
    
    def has_translation(self, field_name, language='en'):
        """Check if translation exists for a field"""
        lang_field = f"{field_name}_{language}"
        if hasattr(self, lang_field):
            value = getattr(self, lang_field, '')
            return bool(value)
        return False


# Template filter registrations
from django import template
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
