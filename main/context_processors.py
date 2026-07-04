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
    unread_notifications_count = 0
    unread_messages_count = 0
    if request.user.is_authenticated:
        try:
            from dashboard.models import Notification, Message
            from django.db.models import Q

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

    return {
        'LANGUAGE_CODE': 'fr',
        'current_year': timezone.now().year,
        'site_settings': site_settings,
        'DASHBOARD_URL': dashboard_url,
        'unread_notifications_count': unread_notifications_count,
        'unread_messages_count': unread_messages_count,
    }
