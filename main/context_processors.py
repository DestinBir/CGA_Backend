from website.models import SiteSettings
from django.utils import timezone


def global_context(request):
    """
    Add global context to templates.
    """
    site_settings = None
    try:
        site_settings = SiteSettings.get_settings()
    except Exception:
        site_settings = None

    return {
        'LANGUAGE_CODE': 'fr',  # Default to French (no translation system)
        'current_year': timezone.now().year,
        'site_settings': site_settings,
    }
