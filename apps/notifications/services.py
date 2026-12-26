"""Single entry point for telling people something happened."""
import logging

from django.conf import settings
from django.db import transaction

from . import webpush
from .models import Category, NotificationPreference, PushDevice, SentReminder

logger = logging.getLogger(__name__)

LEGACY_TYPES = {Category.PROJECT: 'project_deadline', Category.FINANCE: 'payment_received'}
CATEGORIES = {'project_deadline': Category.PROJECT, 'project_overdue': Category.PROJECT,
              'payment_received': Category.FINANCE, 'budget_exceeded': Category.FINANCE}
MAX_DEVICES = 10


def notify(users, title, message, *, category=Category.GENERAL, link=''):
    """Create in-app notifications now; queue e-mails and device alerts after commit."""
    from apps.dashboard.models import Notification

    users = {user.pk: user for user in users if user is not None and user.is_active}
    if not users:
        return 0
    preferences = {p.user_id: p for p in NotificationPreference.objects.filter(user__in=users, category=category)}
    in_app = [u for pk, u in users.items() if pk not in preferences or preferences[pk].in_app]
    Notification.objects.bulk_create([
        Notification(user=user, title=title[:200], message=message, link=link[:200],
                     notification_type=LEGACY_TYPES.get(category, 'general')) for user in in_app], push=False)
    push(users, title, message, category=category, link=link)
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


def push(user_ids, title, message, *, category=Category.GENERAL, link=''):
    """Alert the registered devices of these people, after commit. In-app rows are the caller's business."""
    if not webpush.enabled():
        return
    muted = NotificationPreference.objects.filter(category=category, push=False).values('user')
    devices = list(PushDevice.objects.filter(user__in=list(user_ids), user__is_active=True).exclude(
        user__in=muted).values_list('pk', flat=True))
    if devices:
        # Short on purpose: it shows on a locked screen, and the service refuses more than 4 kB.
        payload = {'title': title[:120], 'body': message[:240], 'url': link if is_local(link) else '/dashboard/notifications/'}
        transaction.on_commit(lambda: _queue_push(devices, payload))


def push_rows(rows):
    """Same, for notifications a module wrote directly."""
    groups = {}
    for row in rows:
        groups.setdefault((row.title, row.message, row.notification_type, row.dashboard_link), set()).add(row.user_id)
    for (title, message, kind, link), users in groups.items():
        push(users, title, message, category=CATEGORIES.get(kind, Category.GENERAL), link=link)


def is_local(link):
    return link.startswith('/') and not link.startswith(('//', '/\\'))


def _queue_push(devices, payload):
    from .tasks import send_push

    for pk in devices:
        try:
            send_push.delay(pk, payload)
        except Exception:
            logger.exception('Device alert could not be queued')


def register_device(user, endpoint, p256dh, auth, label):
    """The same browser keeps one row, and it follows whoever is signed in on it."""
    device, _ = PushDevice.objects.update_or_create(digest=PushDevice.digest_of(endpoint), defaults={
        'user': user, 'endpoint': endpoint, 'p256dh': p256dh, 'auth': auth, 'label': label[:100]})
    extra = list(user.push_devices.exclude(pk=device.pk).values_list('pk', flat=True)[MAX_DEVICES - 1:])
    PushDevice.objects.filter(pk__in=extra).delete()
    return device


def users_allowed(codename, *, exclude=None):
    """Active users holding a permission — the recipients of an approval request."""
    from apps.access.services import can
    from apps.accounts.models import User

    return [u for u in User.objects.filter(is_active=True)
            if can(u, codename) and (exclude is None or u.pk != exclude.pk)]


def once(key):
    """True the first time a reminder key is seen."""
    return SentReminder.objects.get_or_create(key=key[:190])[1]
