def language_context(request):
    """
    Add context to templates.
    """
    return {
        'LANGUAGE_CODE': 'fr',  # Default to French
        'current_year': 2026,
    }
