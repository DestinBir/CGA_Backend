from django.utils import translation


def language_context(request):
    """
    Add language code to template context.
    """
    return {
        'LANGUAGE_CODE': translation.get_language(),
        'current_year': 2026,
    }
