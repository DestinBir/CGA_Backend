def language_context(request):
    """
    Add language context to templates.
    Checks for language preference in cookies, session, or defaults to French.
    """
    # Try to get language from cookie or session
    language = request.COOKIES.get('siteLanguage', 'fr')
    if not language:
        language = request.session.get('language', 'fr')
    
    return {
        'LANGUAGE_CODE': language,
        'current_year': 2026,
    }
