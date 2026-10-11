import logging

from celery import shared_task

logger = logging.getLogger(__name__)


@shared_task
def send_email_task(subject, recipient_list, template_name=None, context=None, html_message=None, from_email=None, sender_type='info'):
    from core.notifications.email import _send_email_sync
    return _send_email_sync(
        subject, recipient_list, template_name, context, html_message, from_email, sender_type, True
    )


@shared_task
def send_newsletter_task(newsletter_id):
    from core.notifications.email import _send_newsletter_sync
    from website.models import Newsletter

    newsletter = Newsletter.objects.get(pk=newsletter_id)
    _send_newsletter_sync(newsletter)
    return newsletter.pk


@shared_task
def send_due_newsletters_task():
    from core.notifications.email import send_due_newsletters

    processed = send_due_newsletters()
    return [(newsletter.pk, sent_count) for newsletter, sent_count in processed]


@shared_task
def send_job_closed_task(job_id):
    from core.notifications.email import _send_job_closed_notifications

    _send_job_closed_notifications(job_id)


@shared_task
def send_application_received_task(application_id):
    from core.notifications.email import send_job_application_received_sync

    send_job_application_received_sync(application_id)


@shared_task
def send_application_decision_task(application_id, old_status=None, new_status=None):
    from core.notifications.email import _send_status_update_sync

    if new_status:
        _send_status_update_sync(application_id, old_status, new_status)


@shared_task
def send_daily_team_report_task():
    from core.notifications.email import send_team_report

    history, sent_count = send_team_report(report_type='daily')
    return {'history_id': history.pk, 'sent_count': sent_count}


@shared_task
def send_weekly_team_report_task():
    from core.notifications.email import send_team_report

    history, sent_count = send_team_report(report_type='weekly')
    return {'history_id': history.pk, 'sent_count': sent_count}


@shared_task
def check_overdue_invoices_task():
    from core.status import InvoiceStatus
    from finance.models import Invoice
    from django.utils import timezone

    today = timezone.localdate()
    overdue = Invoice.objects.filter(
        status=InvoiceStatus.SENT,
        due_date__lt=today,
    )
    count = overdue.count()
    if count:
        overdue.update(status=InvoiceStatus.OVERDUE)
        logger.info('Auto-marked %d invoice(s) as OVERDUE', count)
    return count
