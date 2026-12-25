from celery import shared_task
from django.utils.html import format_html, linebreaks

from apps.core.notifications.email import send_email_with_template


@shared_task(bind=True, max_retries=4, default_retry_delay=60)
def send_notification_email(self, email, title, message, url=''):
    # Through the project's mail helper: it honours the server chosen in the site settings.
    body = linebreaks(message, autoescape=True) + (format_html('<p><a href="{}">Ouvrir dans CGA Enterprise</a></p>', url) if url else '')
    try:
        return send_email_with_template(f'CGA — {title}'.replace('\n', ' ')[:200], [email], html_message=body)
    except OSError as exc:
        raise self.retry(exc=exc) from exc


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
