import logging
from datetime import datetime, timedelta

from django.contrib.auth import get_user_model
from django.core.mail import send_mail, EmailMultiAlternatives, get_connection
from django.db.models import Q
from django.template.loader import render_to_string
from django.urls import reverse
from django.utils.html import strip_tags
from django.conf import settings
from django.utils import timezone
from django.db import transaction

from core.tasks import (
    send_email_task,
    send_newsletter_task,
    send_job_closed_task,
    send_application_decision_task,
    send_application_received_task,
)


logger = logging.getLogger(__name__)


def get_core_team_recipients():
    """Return active core-team users that have a usable email address."""
    from accounts.models import User

    return User.objects.filter(is_active=True, is_core_team=True).exclude(email='').order_by('display_order', 'first_name', 'last_name')


def _get_report_window(report_type='daily', now=None):
    now = now or timezone.now()
    today = timezone.localdate(now)

    if report_type == 'weekly':
        start_date = today - timedelta(days=6)
        start = timezone.make_aware(datetime.combine(start_date, datetime.min.time()))
        label = f"Semaine du {start_date:%d/%m/%Y} au {today:%d/%m/%Y}"
    else:
        start = timezone.make_aware(datetime.combine(today, datetime.min.time()))
        label = f"Journée du {today:%d/%m/%Y}"

    return start, now, label


def collect_team_report_data(report_type='daily', now=None):
    """Collect a compact summary for the daily or weekly team report."""
    from clients.models import Client
    from dashboard.models import Notification
    from finance.models import Expense, Invoice, Payment, Proforma
    from projects.models import Project
    from website.models import Contact, Feedback, NewsletterSubscription, Quote

    now = now or timezone.now()
    period_start, period_end, period_label = _get_report_window(report_type=report_type, now=now)

    sections = []

    sources = [
        (
            'Nouveaux clients',
            Client.objects.filter(created_at__gte=period_start, created_at__lte=period_end).order_by('-created_at'),
            lambda obj: obj.name,
            lambda obj: obj.email or '',
        ),
        (
            'Nouveaux projets',
            Project.objects.filter(created_at__gte=period_start, created_at__lte=period_end).order_by('-created_at'),
            lambda obj: obj.name,
            lambda obj: obj.client.name,
        ),
        (
            'Nouvelles factures',
            Invoice.objects.filter(created_at__gte=period_start, created_at__lte=period_end).order_by('-created_at'),
            lambda obj: obj.invoice_number or f'Facture #{obj.pk}',
            lambda obj: obj.client.name,
        ),
        (
            'Nouveaux proformas',
            Proforma.objects.filter(created_at__gte=period_start, created_at__lte=period_end).order_by('-created_at'),
            lambda obj: obj.proforma_number or f'Proforma #{obj.pk}',
            lambda obj: obj.client.name,
        ),
        (
            'Nouveaux paiements',
            Payment.objects.filter(created_at__gte=period_start, created_at__lte=period_end).order_by('-created_at'),
            lambda obj: f'{obj.amount} USD',
            lambda obj: obj.client.name,
        ),
        (
            'Nouvelles dépenses',
            Expense.objects.filter(created_at__gte=period_start, created_at__lte=period_end).order_by('-created_at'),
            lambda obj: f'{obj.get_category_display()} - {obj.amount} USD',
            lambda obj: obj.description,
        ),
        (
            'Nouveaux contacts',
            Contact.objects.filter(created_at__gte=period_start, created_at__lte=period_end).order_by('-created_at'),
            lambda obj: obj.subject,
            lambda obj: obj.name,
        ),
        (
            'Nouvelles demandes de devis',
            Quote.objects.filter(created_at__gte=period_start, created_at__lte=period_end).order_by('-created_at'),
            lambda obj: obj.project_title,
            lambda obj: obj.company_name,
        ),
        (
            'Nouveaux abonnements newsletter',
            NewsletterSubscription.objects.filter(subscribed_at__gte=period_start, subscribed_at__lte=period_end, status='active').order_by('-subscribed_at'),
            lambda obj: obj.email,
            lambda obj: obj.name or 'Abonné',
        ),
        (
            'Nouveaux retours',
            Feedback.objects.filter(created_at__gte=period_start, created_at__lte=period_end).order_by('-created_at'),
            lambda obj: obj.subject,
            lambda obj: obj.name,
        ),
    ]

    for title, queryset, title_getter, subtitle_getter in sources:
        count = queryset.count()
        if not count:
            continue

        items = []
        for obj in queryset[:5]:
            items.append({
                'title': title_getter(obj),
                'subtitle': subtitle_getter(obj),
            })

        sections.append({
            'title': title,
            'count': count,
            'items': items,
        })

    return {
        'report_type': report_type,
        'period_start': period_start,
        'period_end': period_end,
        'period_label': period_label,
        'sections': sections,
    }


def _build_member_payload(member, report_data):
    from dashboard.models import Notification

    unread_notifications = Notification.objects.filter(
        user=member,
        is_read=False,
    ).order_by('-created_at')[:10]

    return {
        'member_id': member.pk,
        'member_name': member.get_full_name() or member.username,
        'email': member.email,
        'unread_count': unread_notifications.count(),
        'unread_notifications': [
            {
                'title': notification.title,
                'message': notification.message,
                'created_at': notification.created_at,
            }
            for notification in unread_notifications
        ],
        'report_sections': report_data['sections'],
        'period_label': report_data['period_label'],
    }


def record_team_report_history(report_type, report_data, recipient_payloads, sent_count, failed_count, reviewed=False):
    from dashboard.models import TeamReportHistory

    title = f"Rapport {report_type == 'weekly' and 'hebdomadaire' or 'quotidien'} - {report_data['period_label']}"
    history = TeamReportHistory.objects.create(
        report_type=report_type,
        title=title,
        period_start=report_data['period_start'],
        period_end=report_data['period_end'],
        payload={
            'report_type': report_type,
            'period_label': report_data['period_label'],
            'sections': report_data['sections'],
            'recipients': recipient_payloads,
        },
        recipient_count=len(recipient_payloads),
        sent_count=sent_count,
        failed_count=failed_count,
        sent_at=timezone.now() if sent_count else None,
    )

    if reviewed:
        history.reviewed_at = timezone.now()
        history.save(update_fields=['reviewed_at', 'updated_at'])

    return history


def send_team_report(report_type='daily', now=None):
    """Send a daily or weekly report email to each core-team member and store history."""
    from dashboard.models import Notification

    now = now or timezone.now()
    report_data = collect_team_report_data(report_type=report_type, now=now)
    recipients = get_core_team_recipients()
    sent_count = 0
    failed_count = 0
    recipient_payloads = []

    for member in recipients:
        member_payload = _build_member_payload(member, report_data)
        sent = send_email_with_template(
            subject=f"[CGA] {report_type == 'weekly' and 'Rapport hebdomadaire' or 'Rapport quotidien'} - {report_data['period_label']}",
            recipient_list=[member.email],
            template_name='core_team_report.html',
            context={
                'member': member,
                'report_type': report_type,
                'report_label': report_type == 'weekly' and 'Rapport hebdomadaire' or 'Rapport quotidien',
                'period_label': report_data['period_label'],
                'report_sections': report_data['sections'],
                'unread_notifications': member_payload['unread_notifications'],
                'unread_count': member_payload['unread_count'],
                'dashboard_url': getattr(settings, 'DASHBOARD_URL', 'http://localhost:8000/dashboard/'),
            },
            fail_silently=True,
        )
        if sent:
            member_payload['status'] = 'sent'
            sent_count += 1
        else:
            member_payload['status'] = 'failed'
            member_payload['error'] = 'Delivery failed or message rejected by backend.'
            failed_count += 1

        recipient_payloads.append(member_payload)

    history = record_team_report_history(report_type, report_data, recipient_payloads, sent_count, failed_count)
    return history, sent_count


def send_core_team_daily_reminders(now=None):
    """Backward-compatible wrapper for the daily report."""
    return send_team_report(report_type='daily', now=now)


def send_weekly_team_report(now=None):
    """Send the weekly report to the core team."""
    return send_team_report(report_type='weekly', now=now)


def send_daily_team_digest(now=None):
    """Backward-compatible wrapper for the daily report workflow."""
    history, sent_count = send_team_report(report_type='daily', now=now)
    return {
        'history': history,
        'sent_count': sent_count,
    }


def get_email_runtime_config():
    """
    Retourne la configuration email active, prioritairement depuis la base.
    """
    config = {
        'host': settings.EMAIL_HOST,
        'port': settings.EMAIL_PORT,
        'username': settings.EMAIL_HOST_USER,
        'password': settings.EMAIL_HOST_PASSWORD,
        'info_username': getattr(settings, 'INFO_EMAIL_HOST_USER', settings.EMAIL_HOST_USER),
        'info_password': getattr(settings, 'INFO_EMAIL_HOST_PASSWORD', settings.EMAIL_HOST_PASSWORD),
        'newsletter_username': getattr(settings, 'NEWSLETTER_EMAIL_HOST_USER', settings.EMAIL_HOST_USER),
        'newsletter_password': getattr(settings, 'NEWSLETTER_EMAIL_HOST_PASSWORD', settings.EMAIL_HOST_PASSWORD),
        'use_tls': settings.EMAIL_USE_TLS,
        'use_ssl': settings.EMAIL_USE_SSL,
        'timeout': getattr(settings, 'EMAIL_TIMEOUT', None),
        'default_from_email': settings.DEFAULT_FROM_EMAIL,
        'server_email': getattr(settings, 'SERVER_EMAIL', settings.DEFAULT_FROM_EMAIL),
        'info_email': getattr(settings, 'INFO_EMAIL', settings.DEFAULT_FROM_EMAIL),
        'newsletter_email': getattr(settings, 'NEWSLETTER_EMAIL', settings.DEFAULT_FROM_EMAIL),
    }

    try:
        from website.models import SiteSettings

        site_settings = SiteSettings.get_settings()
        if site_settings.smtp_host:
            config.update({
                'host': site_settings.smtp_host,
                'port': site_settings.smtp_port,
                'username': site_settings.smtp_username,
                'password': site_settings.get_smtp_password(),
                'use_tls': site_settings.smtp_use_tls,
                'use_ssl': site_settings.smtp_use_ssl,
                'timeout': site_settings.smtp_timeout,
                'default_from_email': site_settings.default_from_email or config['default_from_email'],
                'server_email': site_settings.server_email or config['server_email'],
                'info_email': site_settings.info_email or config['info_email'],
                'newsletter_email': site_settings.newsletter_email or config['newsletter_email'],
            })
    except Exception:
        pass

    return config


def email_delivery_is_configured():
    config = get_email_runtime_config()
    has_info = bool(config['host'] and config['info_username'] and config['info_password'])
    has_newsletter = bool(config['host'] and config['newsletter_username'] and config['newsletter_password'])
    has_legacy = bool(config['host'] and config['username'] and config['password'])
    return has_info or has_newsletter or has_legacy


def email_delivery_is_configured_for(sender_type='info'):
    config = get_email_runtime_config()
    username = config['newsletter_username'] if sender_type == 'newsletter' else config['info_username']
    password = config['newsletter_password'] if sender_type == 'newsletter' else config['info_password']
    return bool(config['host'] and username and password)


def email_backend_can_send():
    """
    Return True when the active backend can process messages.

    In production this usually means SMTP credentials are configured. In local
    development the project intentionally falls back to Django's console backend,
    which is still valid for scheduled-task verification and logging.
    """
    smtp_backend = 'django.core.mail.backends.smtp.EmailBackend'
    return email_delivery_is_configured() or settings.EMAIL_BACKEND != smtp_backend


def get_email_connection_for_runtime(sender_type='info', fail_silently=False):
    """
    Build an email connection without bypassing Django's EMAIL_BACKEND.

    Dynamic SMTP settings from SiteSettings are used only when they are complete.
    Otherwise Django's configured backend is used as-is, which keeps the console
    backend working for development and scheduled task tests.
    """
    if not email_delivery_is_configured_for(sender_type=sender_type):
        return get_connection(fail_silently=fail_silently)

    email_config = get_email_runtime_config()
    username = email_config['newsletter_username'] if sender_type == 'newsletter' else email_config['info_username']
    password = email_config['newsletter_password'] if sender_type == 'newsletter' else email_config['info_password']
    return get_connection(
        host=email_config['host'],
        port=email_config['port'],
        username=username,
        password=password,
        use_tls=email_config['use_tls'],
        use_ssl=email_config['use_ssl'],
        timeout=email_config['timeout'],
        fail_silently=fail_silently,
    )


def _send_email_sync(subject, recipient_list, template_name, context, html_message, from_email, sender_type, fail_silently):
    """Internal synchronous email send (used by both sync and async paths)."""
    email_config = get_email_runtime_config()
    if not from_email:
        from_email = (
            email_config['newsletter_email']
            if sender_type == 'newsletter'
            else email_config['info_email']
        )
    if context is None:
        context = {}
    context.setdefault('site_url', getattr(settings, 'SITE_URL', 'http://127.0.0.1:8100').rstrip('/'))
    try:
        if template_name and context:
            html_message = render_to_string(f'emails/{template_name}', context)
        if html_message:
            text_message = strip_tags(html_message)
            connection = get_email_connection_for_runtime(sender_type=sender_type, fail_silently=fail_silently)
            msg = EmailMultiAlternatives(
                subject=subject, body=text_message, from_email=from_email,
                to=recipient_list, connection=connection,
            )
            msg.attach_alternative(html_message, 'text/html')
            return msg.send()
        connection = get_email_connection_for_runtime(sender_type=sender_type, fail_silently=fail_silently)
        return send_mail(subject, '', from_email, recipient_list, connection=connection, fail_silently=fail_silently)
    except Exception as exc:
        logger.exception('Email send failed (sender_type=%s, subject=%s, recipients=%s): %s', sender_type, subject, recipient_list, exc)
        if not fail_silently:
            raise


def send_email_async(subject, recipient_list, template_name=None, context=None, html_message=None, from_email=None, sender_type='info'):
    """
    Send email in the background through Celery to avoid blocking the request.
    """
    send_email_task.delay(
        subject, recipient_list, template_name, context, html_message, from_email, sender_type
    )


def send_email_with_template(
    subject,
    recipient_list,
    template_name=None,
    context=None,
    html_message=None,
    from_email=None,
    sender_type='info',
    fail_silently=False,
):
    """
    Send email with optional HTML template.
    
    Args:
        subject: Email subject
        recipient_list: List of recipient emails
        template_name: Path to email template (relative to templates/emails/)
        context: Template context dict
        html_message: Raw HTML if not using template
        from_email: Sender email (overrides sender_type if provided)
        sender_type: 'info' (system outreach) or 'newsletter'
        fail_silently: Whether to suppress exceptions
        
    Returns:
        Number of messages sent
    """
    email_config = get_email_runtime_config()
    if not from_email:
        from_email = (
            email_config['newsletter_email']
            if sender_type == 'newsletter'
            else email_config['info_email']
        )
    
    # Inject site_url for absolute URLs in email templates (logo, links)
    if context is None:
        context = {}
    context.setdefault('site_url', getattr(settings, 'SITE_URL', 'http://127.0.0.1:8100').rstrip('/'))

    try:
        if template_name and context:
            html_message = render_to_string(f'emails/{template_name}', context)

        if html_message:
            text_message = strip_tags(html_message)
            connection = get_email_connection_for_runtime(sender_type=sender_type, fail_silently=fail_silently)
            msg = EmailMultiAlternatives(
                subject=subject,
                body=text_message,
                from_email=from_email,
                to=recipient_list,
                connection=connection,
            )
            msg.attach_alternative(html_message, 'text/html')
            return msg.send()

        # Fallback to simple email
        connection = get_email_connection_for_runtime(sender_type=sender_type, fail_silently=fail_silently)
        return send_mail(
            subject,
            '',  # No message body; template should be used
            from_email,
            recipient_list,
            connection=connection,
            fail_silently=fail_silently,
        )
    except Exception as exc:
        logger.exception(
            'Email send failed (sender_type=%s, subject=%s, recipients=%s): %s',
            sender_type,
            subject,
            recipient_list,
            exc,
        )
        return 0


def send_new_client_notification(client):
    """Send notification when new client is created (async)"""
    info_email = get_email_runtime_config()['info_email']
    
    send_email_async(
        subject=f'[CGA] New Client: {client.name}',
        recipient_list=[info_email],
        template_name='new_client.html',
        context={
            'client': client,
            'dashboard_url': getattr(settings, 'DASHBOARD_URL', 'http://localhost:8000/dashboard/'),
        }
    )


def send_new_project_notification(project):
    """Send notification when new project is created (async)"""
    info_email = get_email_runtime_config()['info_email']
    
    send_email_async(
        subject=f'[CGA] New Project: {project.name}',
        recipient_list=[info_email],
        template_name='new_project.html',
        context={
            'project': project,
            'client': project.client,
            'dashboard_url': getattr(settings, 'DASHBOARD_URL', 'http://localhost:8000/dashboard/'),
        }
    )


def send_new_invoice_notification(invoice):
    """Send notification when new invoice is created (async to avoid blocking)"""
    info_email = getattr(settings, 'INFO_EMAIL', settings.DEFAULT_FROM_EMAIL)
    
    send_email_async(
        subject=f'[CGA] New Invoice: #{invoice.id}',
        recipient_list=[info_email],
        template_name='new_invoice.html',
        context={
            'invoice': invoice,
            'project': invoice.project if hasattr(invoice, 'project') else None,
            'dashboard_url': getattr(settings, 'DASHBOARD_URL', 'http://localhost:8000/dashboard/'),
        }
    )


def send_newsletter_confirmation(subscription, confirm_url=''):
    """Send confirmation email to newsletter subscriber (double opt-in)."""
    send_email_with_template(
        subject='Confirmez votre abonnement à la newsletter CGA',
        recipient_list=[subscription.email],
        template_name='newsletter_confirmation.html',
        context={
            'email': subscription.email,
            'name': subscription.name,
            'confirm_url': confirm_url,
            'subscription': subscription,
        },
        sender_type='newsletter',
    )


def notify_newsletter_system(email, name=''):
    """Notify newsletter system of new subscription"""
    newsletter_email = get_email_runtime_config()['newsletter_email']
    
    send_email_with_template(
        subject='[Newsletter] New Subscriber',
        recipient_list=[newsletter_email],
        template_name='newsletter_new_subscriber.html',
        context={
            'email': email,
            'name': name,
            'timestamp': timezone.now(),
        },
        sender_type='newsletter',
    )


def send_contact_form_confirmation(contact_message):
    """Send confirmation to user who submitted contact form"""
    send_email_with_template(
        subject='CGA - We received your message',
        recipient_list=[contact_message.email],
        template_name='contact_confirmation.html',
        context={'message': contact_message},
    )


def notify_contact_received(contact_message):
    """Notify admin that contact form was received"""
    info_email = get_email_runtime_config()['info_email']
    
    send_email_with_template(
        subject=f'[Contact] New message from {contact_message.name}',
        recipient_list=[info_email],
        template_name='contact_admin_notification.html',
        context={
            'message': contact_message,
            'dashboard_url': getattr(settings, 'DASHBOARD_URL', 'http://localhost:8000/dashboard/'),
        }
    )


def _build_newsletter_context(subscriber, newsletter, base_unsubscribe_url):
    """Build template context for a single newsletter recipient."""
    from django.conf import settings
    site_url = getattr(settings, 'SITE_URL', 'http://127.0.0.1:8100').rstrip('/')
    return {
        'subscriber_name': subscriber.name or subscriber.email.split('@')[0],
        'subscriber_email': subscriber.email,
        'content_html': newsletter.content_html,
        'unsubscribe_url': base_unsubscribe_url + str(subscriber.token) + '/',
        'newsletter_title': newsletter.title,
        'site_url': site_url,
    }


def send_newsletter_to_subscribers(newsletter):
    """Send newsletter asynchronously through Celery."""
    send_newsletter_task.delay(newsletter.pk)
    return newsletter.get_active_subscribers().count()


def _send_newsletter_sync(newsletter):
    """Synchronous newsletter sending (used by async wrapper)."""
    from website.models import NewsletterLog

    subscribers = newsletter.get_active_subscribers()
    recipient_count = subscribers.count()
    newsletter.recipient_count = recipient_count

    if not subscribers.exists():
        newsletter.status = 'failed'
        newsletter.recipient_count = 0
        newsletter.sent_count = 0
        newsletter.failed_count = 0
        newsletter.save(update_fields=['status', 'recipient_count', 'sent_count', 'failed_count', 'updated_at'])
        raise ValueError("Aucun abonné actif trouvé")

    newsletter.logs.all().delete()
    newsletter.status = 'sending'
    newsletter.sent_count = 0
    newsletter.failed_count = 0
    newsletter.unsubscribed_count = 0
    newsletter.bounced_count = 0
    newsletter.sent_at = None
    newsletter.save(update_fields=[
        'status', 'recipient_count', 'sent_count', 'failed_count',
        'unsubscribed_count', 'bounced_count', 'sent_at', 'updated_at',
    ])

    from django.conf import settings
    base_unsubscribe_url = getattr(
        settings, 'SITE_URL', 'http://127.0.0.1:8100'
    ).rstrip('/') + '/newsletter/unsubscribe/'

    sent_count = 0
    failed_count = 0
    unsubscribed_count = 0
    bounced_count = 0
    batch_size = newsletter.batch_size or 50

    try:
        email_config = get_email_runtime_config()
        from_email = email_config['newsletter_email']
        connection = get_email_connection_for_runtime(sender_type='newsletter')

        subscriber_list = list(subscribers.iterator())
        log_entries = []

        with connection:
            for i, subscriber in enumerate(subscriber_list):
                try:
                    context = _build_newsletter_context(subscriber, newsletter, base_unsubscribe_url)
                    html_message = render_to_string('emails/newsletter_send.html', context)
                    text_message = strip_tags(html_message)

                    msg = EmailMultiAlternatives(
                        subject=newsletter.subject,
                        body=text_message,
                        from_email=from_email,
                        to=[subscriber.email],
                        connection=connection,
                    )
                    msg.attach_alternative(html_message, 'text/html')
                    msg.send()

                    sent_count += 1
                    log_entries.append(NewsletterLog(
                        newsletter=newsletter,
                        subscriber=subscriber,
                        email=subscriber.email,
                        status='success',
                    ))
                except Exception as exc:
                    error_str = str(exc)
                    if 'unsubscribed' in error_str.lower() or 'bounced' in error_str.lower():
                        if 'unsubscribed' in error_str.lower():

                            unsubscribed_count += 1
                        else:
                            bounced_count += 1
                    else:
                        failed_count += 1
                    log_entries.append(NewsletterLog(
                        newsletter=newsletter,
                        subscriber=subscriber,
                        email=subscriber.email,
                        status='failed' if 'unsubscribed' not in error_str.lower() and 'bounced' not in error_str.lower() else 'bounced' if 'bounced' in error_str.lower() else 'unsubscribed',
                    ))

                if log_entries and (len(log_entries) >= batch_size or i == len(subscriber_list) - 1):
                    NewsletterLog.objects.bulk_create(log_entries)
                    log_entries = []

    except Exception as exc:
        failed_count = recipient_count - sent_count
        logger.exception(f'Newsletter sending failed mid-process for {newsletter.id}: {exc}')
    finally:
        newsletter.sent_count = sent_count
        newsletter.failed_count = failed_count
        newsletter.unsubscribed_count = unsubscribed_count
        newsletter.bounced_count = bounced_count
        newsletter.status = 'sent' if sent_count > 0 else 'failed'
        if sent_count > 0:
            newsletter.sent_at = timezone.now()
        newsletter.save(update_fields=[
            'status', 'sent_count', 'failed_count',
            'unsubscribed_count', 'bounced_count', 'sent_at', 'updated_at',
        ])
        logger.info(
            'Newsletter %s done: sent=%d, failed=%d, unsubscribed=%d, bounced=%d',
            newsletter.id, sent_count, failed_count, unsubscribed_count, bounced_count,
        )


def send_due_newsletters(now=None):
    """
    Envoie toutes les newsletters programmées arrivées à échéance.
    """
    from website.models import Newsletter

    now = now or timezone.now()
    due_newsletters = Newsletter.objects.filter(
        status='scheduled',
        scheduled_at__isnull=False,
        scheduled_at__lte=now,
    ).order_by('scheduled_at', 'created_at')

    processed = []
    for newsletter in due_newsletters:
        with transaction.atomic():
            locked_newsletter = Newsletter.objects.select_for_update().get(pk=newsletter.pk)
            if locked_newsletter.status != 'scheduled':
                continue
            try:
                sent_count = send_newsletter_to_subscribers(locked_newsletter)
            except Exception:
                locked_newsletter.refresh_from_db()
                processed.append((locked_newsletter, locked_newsletter.sent_count))
                continue

            processed.append((locked_newsletter, sent_count))

    return processed


# ============================================================================
# HIRING NOTIFICATIONS
# ============================================================================


def _collect_application_recap(application):
    """Construit les listes d'informations et de fichiers pour l'email de réception."""
    answers_items = []
    if isinstance(application.answers, dict) and application.answers:
        for key, value in application.answers.items():
            question = key.replace('_', ' ').capitalize() if isinstance(key, str) else str(key)
            if isinstance(value, (list, tuple)):
                value = ', '.join(str(v) for v in value)
            answers_items.append((question, value))

    files = []
    for label, field in (
        ('Photo', application.photo),
        ('CV', application.cv),
        ('Lettre de motivation (fichier)', application.cover_letter_file),
        ('Relevé de notes', application.transcript),
        ('Fichiers additionnels', application.additional_files),
    ):
        if field:
            files.append((label, field.name.rsplit('/', 1)[-1]))

    return answers_items, files


def send_job_application_received_sync(application_id):
    """
    Email de réception envoyé au candidat après soumission avec TOUTES les
    informations soumises pour vérification. Copie aux équipes internes.
    """
    from website.models import JobApplication

    try:
        application = JobApplication.objects.select_related('job').get(pk=application_id)
        job = application.job
        answers_items, files = _collect_application_recap(application)

        subject = f"Candidature reçue — {job.title if job else application.desired_position}"
        html_message = render_to_string('emails/job_application_received.html', {
            'application': application,
            'job': job,
            'answers_items': answers_items,
            'files': files,
            'site_url': getattr(settings, 'SITE_URL', 'http://127.0.0.1:8100').rstrip('/'),
        })
        text_message = strip_tags(html_message)

        staff_emails = list(
            get_user_model().objects.filter(
                is_active=True,
                role__in=('admin', 'direction', 'project_manager', 'marketing'),
            ).exclude(email='').values_list('email', flat=True)
        )

        email = EmailMultiAlternatives(
            subject=subject,
            body=text_message,
            from_email=settings.DEFAULT_FROM_EMAIL,
            to=[application.email],
            cc=staff_emails,
        )
        email.attach_alternative(html_message, "text/html")
        email.send(fail_silently=False)

        logger.info('Application reception email sent to %s (cc staff: %d)', application.email, len(staff_emails))
    except Exception as exc:
        logger.exception(f'Error sending application reception email to application {application_id}: {exc}')


def send_job_application_received(application):
    """Email de réception (async via Celery)."""
    send_application_received_task.delay(application.pk)


def _send_job_closed_notifications(job_id):
    """Send job closed notifications in background thread."""
    from website.models import JobListing, JobApplication
    try:
        job = JobListing.objects.get(pk=job_id)
        applications = JobApplication.objects.filter(
            Q(job=job) | Q(desired_position__icontains=job.title),
            status__in=['new', 'screening'],
        )
        sent_count = 0
        failed_count = 0
        for application in applications:
            try:
                subject = f"Mise à jour: Annonce {job.title}"
                html_message = render_to_string('emails/job_closed_notification.html', {
                    'application': application,
                    'job': job,
                    'site_url': getattr(settings, 'SITE_URL', 'http://127.0.0.1:8100').rstrip('/'),
                })
                text_message = strip_tags(html_message)
                email = EmailMultiAlternatives(
                    subject=subject, body=text_message,
                    from_email=settings.DEFAULT_FROM_EMAIL,
                    to=[application.email],
                )
                email.attach_alternative(html_message, "text/html")
                email.send(fail_silently=False)
                sent_count += 1
            except Exception:
                failed_count += 1
                logger.exception('Error sending job closed notification to %s', application.email)
        logger.info('Job closed notifications: %d sent, %d failed for job %s', sent_count, failed_count, job_id)
    except Exception:
        logger.exception('Failed to send job closed notifications for job %s', job_id)


def notify_applicants_on_job_closed(job):
    """Notify applicants when a job listing is closed (async)."""
    send_job_closed_task.delay(job.pk)


def _send_status_update_sync(application_id, old_status, new_status):
    """
    Envoie l'email de mise à jour de statut d'une candidature.
    - accepted: provisionne le compte (rôle stagiaire + mot de passe par défaut)
      et envoie les identifiants de connexion au dashboard.
    - rejected / screening / interview / archived: email dédié ou générique.
    """
    from website.models import JobApplication
    from core.services.applications import handle_application_acceptance

    try:
        application = JobApplication.objects.select_related('job').get(pk=application_id)
        job = application.job
        feedback = application.notes

        if new_status == 'accepted':
            credentials = handle_application_acceptance(application)
            domain = getattr(settings, 'SITE_URL', '').rstrip('/') or f'https://{settings.DEFAULT_FROM_EMAIL.split("@")[-1]}'
            login_url = f'{domain}{reverse("accounts:login")}'
            subject = f"Bonne nouvelle ! Votre candidature pour {job.title if job else application.desired_position} a été acceptée"
            html_message = render_to_string('emails/application_accepted.html', {
                'application': application,
                'job': job,
                'feedback': feedback,
                'username': credentials['username'],
                'default_password': credentials['password'],
                'login_url': login_url,
                'site_url': domain,
            })
        else:
            STATUS_INFO = {
                'new': (
                    'Candidature enregistrée',
                    'Nous avons bien reçu votre dossier, il va être étudié par notre équipe.',
                    '',
                ),
                'screening': (
                    'Présélection',
                    'Votre profil a retenu notre attention : votre dossier est en cours de présélection.',
                    '',
                ),
                'interview': (
                    'Entretien',
                    'Félicitations, vous êtes présélectionné(e) pour un entretien. Notre équipe vous contactera très prochainement pour convenir d\'un créneau.',
                    '',
                ),
                'archived': (
                    'Candidature archivée',
                    'Votre candidature a été archivée. Elle reste consultable et nous vous encourageons à postuler à nos futures offres.',
                    '',
                ),
            }
            headline, message, box_class = STATUS_INFO.get(new_status, (
                'Mise à jour',
                f'Le statut de votre candidature est maintenant : {application.get_status_display()}.',
                '',
            ))
            subject = f"Mise à jour concernant votre candidature — {job.title if job else application.desired_position}"
            html_message = render_to_string('emails/application_status_update.html', {
                'application': application,
                'job': job,
                'feedback': feedback,
                'status_label': application.get_status_display(),
                'status_headline': headline,
                'status_message': message,
                'status_box_class': box_class,
                'site_url': getattr(settings, 'SITE_URL', 'http://127.0.0.1:8100').rstrip('/'),
            })

        text_message = strip_tags(html_message)
        email = EmailMultiAlternatives(
            subject=subject, body=text_message,
            from_email=settings.DEFAULT_FROM_EMAIL,
            to=[application.email],
        )
        email.attach_alternative(html_message, "text/html")
        email.send(fail_silently=False)
        logger.info('Application status email (%s -> %s) sent to %s', old_status, new_status, application.email)
    except Exception:
        logger.exception('Error sending status update for application %s', application_id)


def notify_application_status_change(application_id, old_status, new_status):
    """Envoie la notification de changement de statut (async via Celery)."""
    send_application_decision_task.delay(application_id, old_status, new_status)


def send_application_decision(application, decision, feedback=None):
    """Rétrocompatibilité: decision 'accepted'/'rejected'."""
    notify_application_status_change(application.pk, None, decision)
