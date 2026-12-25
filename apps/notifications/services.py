"""Single entry point for telling people something happened."""
import logging

from django.conf import settings
from django.db import transaction

from .models import Category, NotificationPreference, SentReminder

logger = logging.getLogger(__name__)

LEGACY_TYPES = {Category.PROJECT: 'project_deadline', Category.FINANCE: 'payment_received'}


def notify(users, title, message, *, category=Category.GENERAL, link=''):
    """Create in-app notifications now and queue e-mails after commit."""
    from apps.dashboard.models import Notification

    users = {user.pk: user for user in users if user is not None and user.is_active}
    if not users:
        return 0
    preferences = {p.user_id: p for p in NotificationPreference.objects.filter(user__in=users, category=category)}
    in_app = [u for pk, u in users.items() if pk not in preferences or preferences[pk].in_app]
    Notification.objects.bulk_create([
        Notification(user=user, title=title[:200], message=message, link=link[:200],
                     notification_type=LEGACY_TYPES.get(category, 'general')) for user in in_app])
    emails = [u.email for pk, u in users.items() if pk in preferences and preferences[pk].email and u.email]
    if emails:
        transaction.on_commit(lambda: _queue(emails, title, message, link))
    return len(in_app)


def _queue(emails, title, message, link):
    from .tasks import send_notification_email

    url = f'{settings.SITE_URL}{link}' if link.startswith('/') else ''
    for email in emails:
        try:
            send_notification_email.delay(email, title, message, url)
        except Exception:
            logger.exception('Notification e-mail could not be queued')


def users_allowed(codename, *, exclude=None):
    """Active users holding a permission — the recipients of an approval request."""
    from apps.accounts.models import User
    from apps.access.services import can

    return [u for u in User.objects.filter(is_active=True)
            if can(u, codename) and (exclude is None or u.pk != exclude.pk)]


def once(key):
    """True the first time a reminder key is seen."""
    return SentReminder.objects.get_or_create(key=key[:190])[1]
