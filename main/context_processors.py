def global_context(request):
    """
    Add global context to templates.
    """
    return {
        'LANGUAGE_CODE': 'fr',  # Default to French (no translation system)
        'current_year': 2026,
    }
