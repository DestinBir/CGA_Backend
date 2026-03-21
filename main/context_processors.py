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

    # Build dynamic dashboard URL based on request
    dashboard_url = request.build_absolute_uri('/dashboard/')

    return {
        'LANGUAGE_CODE': 'fr',  # Default to French (no translation system)
        'current_year': timezone.now().year,
        'site_settings': site_settings,
        'DASHBOARD_URL': dashboard_url,
    }
