from apps.website.models import LegalPage, SiteSettings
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

    dashboard_url = request.build_absolute_uri('/dashboard/')
    unread_notifications_count = 0
    unread_messages_count = 0
    is_mentor = False

    if request.user.is_authenticated:
        try:
            from apps.dashboard.models import Notification, Message

            unread_notifications_count = Notification.objects.filter(
                user=request.user,
                is_read=False,
            ).count()
            unread_messages_count = Message.objects.filter(
                conversation__participants=request.user,
                is_read=False,
            ).exclude(sender=request.user).count()
        except Exception:
            unread_notifications_count = 0
            unread_messages_count = 0

        try:
            is_mentor = hasattr(request.user, 'mentor_profile')
        except Exception:
            is_mentor = False

    return {
        'LANGUAGE_CODE': 'fr',
        'current_year': timezone.now().year,
        'site_settings': site_settings,
        'public_legal_pages': LegalPage.objects.filter(is_active=True).only('title', 'slug'),
        'DASHBOARD_URL': dashboard_url,
        'unread_notifications_count': unread_notifications_count,
        'unread_messages_count': unread_messages_count,
        'is_mentor': is_mentor,
        'STAFF_ROLES': ('admin', 'direction', 'marketing', 'project_manager'),
    }
