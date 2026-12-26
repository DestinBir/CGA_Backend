import logging

import urllib3
from celery import shared_task
from django.utils import timezone
from django.utils.html import format_html, linebreaks

from apps.core.notifications.email import send_email_with_template
from apps.integrations import http

from . import webpush
from .models import PushDevice

logger = logging.getLogger(__name__)


@shared_task(bind=True, max_retries=4, default_retry_delay=60)
def send_notification_email(self, email, title, message, url=''):
    # Through the project's mail helper: it honours the server chosen in the site settings.
    body = linebreaks(message, autoescape=True) + (format_html('<p><a href="{}">Ouvrir dans CGA Enterprise</a></p>', url) if url else '')
    try:
        return send_email_with_template(f'CGA — {title}'.replace('\n', ' ')[:200], [email], html_message=body)
    except OSError as exc:
        raise self.retry(exc=exc) from exc


@shared_task(bind=True, max_retries=3)
def send_push(self, device_pk, payload):
    device = PushDevice.objects.filter(pk=device_pk, user__is_active=True).first()
    if device is None or not webpush.enabled():
        return 'skipped'
    try:
        status = webpush.send(device.endpoint, device.p256dh, device.auth, payload)
    except (http.UnsafeAddress, urllib3.exceptions.HTTPError) as error:
        status, reason = 0, type(error).__name__
    else:
        reason = f'HTTP {status}'
    if 200 <= status < 300:
        PushDevice.objects.filter(pk=device.pk).update(last_sent_at=timezone.now())
        return 'sent'
    if status in (404, 410):            # permission withdrawn or browser reinstalled
        device.delete()
        return 'gone'
    if (status in (0, 429) or status >= 500) and not self.request.is_eager:
        raise self.retry(countdown=60 * 4 ** self.request.retries)
    # The address identifies the person's browser: it stays out of the logs.
    logger.warning('Device alert refused by the push service: %s (device %s)', reason, device.pk)
    return 'failed'


@shared_task
def send_deadline_reminders():
    from .reminders import run
    return run()


@shared_task
def close_expired():
    """Before the reminders: records whose end date has passed change status."""
    from apps.crm.services import expire
    from apps.hr.services import expire_contracts

    return expire_contracts() + expire()
