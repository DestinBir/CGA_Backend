"""
Centralized email and notification utilities.
All email sending should go through here for consistent formatting and tracking.
"""

import logging
from datetime import datetime, timedelta

from django.core.mail import send_mail, EmailMultiAlternatives, get_connection
from django.template.loader import render_to_string
from django.utils.html import escape, strip_tags
from django.conf import settings
from django.utils import timezone
from django.utils.module_loading import import_string


logger = logging.getLogger(__name__)


def get_core_team_recipients():
    """Return active core-team users that have a usable email address."""
    from apps.accounts.models import User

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
    from apps.clients.models import Client
    from apps.dashboard.models import Notification
    from apps.finance.models import Expense, Invoice, Payment, Proforma
    from apps.projects.models import Project
    from apps.website.models import Contact, Feedback, NewsletterSubscription, Quote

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
            NewsletterSubscription.objects.filter(subscribed_at__gte=period_start, subscribed_at__lte=period_end, is_active=True).order_by('-subscribed_at'),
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
    from apps.dashboard.models import Notification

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
    from apps.dashboard.models import TeamReportHistory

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
    from apps.dashboard.models import Notification

    now = now or timezone.now()
    report_data = collect_team_report_data(report_type=report_type, now=now)
    recipients = get_core_team_recipients()
    sent_count = 0
    failed_count = 0
    recipient_payloads = []

    for member in recipients:
        member_payload = _build_member_payload(member, report_data)
        try:
            send_email_with_template(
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
            )
            member_payload['status'] = 'sent'
            sent_count += 1
        except Exception as exc:
            member_payload['status'] = 'failed'
            member_payload['error'] = str(exc)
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
        'use_tls': settings.EMAIL_USE_TLS,
        'use_ssl': settings.EMAIL_USE_SSL,
        'timeout': getattr(settings, 'EMAIL_TIMEOUT', None),
        'default_from_email': settings.DEFAULT_FROM_EMAIL,
        'server_email': getattr(settings, 'SERVER_EMAIL', settings.DEFAULT_FROM_EMAIL),
        'info_email': getattr(settings, 'INFO_EMAIL', settings.DEFAULT_FROM_EMAIL),
        'newsletter_email': getattr(settings, 'NEWSLETTER_EMAIL', settings.DEFAULT_FROM_EMAIL),
    }

    try:
        from apps.website.models import SiteSettings

        site_settings = SiteSettings.get_settings()
        if site_settings.smtp_host:
            config.update({
                'host': site_settings.smtp_host,
                'port': site_settings.smtp_port,
                'username': site_settings.smtp_username,
                'password': site_settings.smtp_password,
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
    return bool(config['host'] and config['username'] and config['password'])


def email_backend_can_send():
    backend = import_string(settings.EMAIL_BACKEND)
    from django.core.mail.backends.console import EmailBackend as ConsoleBackend
    from django.core.mail.backends.dummy import EmailBackend as DummyBackend
    from django.core.mail.backends.smtp import EmailBackend as SMTPBackend

    if issubclass(backend, (ConsoleBackend, DummyBackend)):
        return False
    if issubclass(backend, SMTPBackend):
        return email_delivery_is_configured()
    return True


def send_email_with_template(
    subject,
    recipient_list,
    template_name=None,
    context=None,
    html_message=None,
    from_email=None,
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
        from_email: Sender email (defaults to DEFAULT_FROM_EMAIL)
        fail_silently: Whether to suppress exceptions
        
    Returns:
        Number of messages sent
    """
    email_config = get_email_runtime_config()
    from_email = from_email or email_config['default_from_email']
    
    if template_name and context:
        html_message = render_to_string(f'emails/{template_name}', context)
    
    if html_message:
        text_message = strip_tags(html_message)
        connection = get_connection(
            host=email_config['host'],
            port=email_config['port'],
            username=email_config['username'],
            password=email_config['password'],
            use_tls=email_config['use_tls'],
            use_ssl=email_config['use_ssl'],
            timeout=email_config['timeout'],
            fail_silently=fail_silently,
        )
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
    connection = get_connection(
        host=email_config['host'],
        port=email_config['port'],
        username=email_config['username'],
        password=email_config['password'],
        use_tls=email_config['use_tls'],
        use_ssl=email_config['use_ssl'],
        timeout=email_config['timeout'],
        fail_silently=fail_silently,
    )
    return send_mail(
        subject,
        '',  # No message body; template should be used
        from_email,
        recipient_list,
        connection=connection,
        fail_silently=fail_silently,
    )


def send_email_async(subject, recipient_list, **kwargs):
    """Queue an email without passing Django model instances to Celery."""
    from apps.core.tasks import send_email_task

    template_name = kwargs.pop('template_name', None)
    context = kwargs.pop('context', None)
    if template_name and context:
        kwargs['html_message'] = render_to_string(f'emails/{template_name}', context)
    try:
        return send_email_task.delay(
            subject,
            list(recipient_list),
            html_message=kwargs.get('html_message'),
            from_email=kwargs.get('from_email'),
        )
    except Exception:
        logger.exception('Unable to queue email; sending synchronously')
        return send_email_with_template(subject, recipient_list, **kwargs)


def _send_email_sync(subject, recipient_list, template_name=None, context=None,
                     html_message=None, from_email=None, sender_type='info',
                     fail_silently=False):
    return send_email_with_template(
        subject,
        recipient_list,
        template_name=template_name,
        context=context,
        html_message=html_message,
        from_email=from_email,
        fail_silently=fail_silently,
    )


def send_job_application_confirmation(application, job=None):
    title = getattr(job, 'title', None) or application.desired_position
    return send_email_async(
        f'CGA - Confirmation de votre candidature',
        [application.email],
        html_message=(
            f'<p>Bonjour {escape(application.full_name)},</p>'
            f'<p>Nous avons bien reçu votre candidature pour <strong>{escape(title)}</strong>.</p>'
            '<p>Notre équipe reviendra vers vous après étude de votre dossier.</p>'
        ),
    )


def send_application_decision(application, decision, feedback=None):
    _send_decision_email(application.pk, decision, feedback)


def _send_decision_email(application_id, decision, feedback=None):
    from apps.website.models import JobApplication
    application = JobApplication.objects.get(pk=application_id)
    label = 'acceptée' if decision == 'accepted' else 'rejetée'
    message = f'<p>Votre candidature a été <strong>{label}</strong>.</p>'
    if feedback:
        message += f'<p>{escape(feedback)}</p>'
    return send_email_async(f'CGA - Décision sur votre candidature', [application.email], html_message=message)


def notify_applicants_on_job_closed(job):
    from apps.website.models import JobApplication
    applications = JobApplication.objects.filter(
        desired_position__iexact=job.title,
    ).exclude(email='')
    for application in applications.iterator():
        send_email_async(
            f'CGA - Offre clôturée : {job.title}',
            [application.email],
            html_message=f'<p>L’offre <strong>{job.title}</strong> est maintenant clôturée.</p>',
        )


def _send_job_closed_notifications(job_id):
    from apps.website.models import JobListing
    notify_applicants_on_job_closed(JobListing.objects.get(pk=job_id))


def _send_newsletter_sync(newsletter):
    return send_newsletter_to_subscribers(newsletter)


def send_new_client_notification(client):
    """Send notification when new client is created"""
    info_email = get_email_runtime_config()['info_email']
    
    send_email_with_template(
        subject=f'[CGA] New Client: {client.name}',
        recipient_list=[info_email],
        template_name='new_client.html',
        context={
            'client': client,
            'dashboard_url': getattr(settings, 'DASHBOARD_URL', 'http://localhost:8000/dashboard/'),
        }
    )


def send_new_project_notification(project):
    """Send notification when new project is created"""
    info_email = get_email_runtime_config()['info_email']
    
    send_email_with_template(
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
    """Send notification when new invoice is created"""
    info_email = getattr(settings, 'INFO_EMAIL', settings.DEFAULT_FROM_EMAIL)
    
    send_email_with_template(
        subject=f'[CGA] New Invoice: #{invoice.id}',
        recipient_list=[info_email],
        template_name='new_invoice.html',
        context={
            'invoice': invoice,
            'project': invoice.project if hasattr(invoice, 'project') else None,
            'dashboard_url': getattr(settings, 'DASHBOARD_URL', 'http://localhost:8000/dashboard/'),
        }
    )


def send_newsletter_confirmation(subscription, confirm_url):
    """Send confirmation email to newsletter subscriber"""
    if not email_backend_can_send():
        raise ValueError("L'envoi est désactivé : configurez un backend email valide.")
    sent = send_email_with_template(
        subject='Bienvenue à la CGA Newsletter / Welcome to CGA Newsletter',
        recipient_list=[subscription.email],
        template_name='newsletter_confirmation.html',
        context={'email': subscription.email, 'name': subscription.name, 'confirm_url': confirm_url},
    )
    if sent != 1:
        raise RuntimeError("Le backend email n'a pas confirmé l'envoi.")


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


def send_newsletter_to_subscribers(newsletter):
    """
    Envoie une newsletter à tous les abonnés actifs
    
    Args:
        newsletter: Instance Newsletter à envoyer
    """
    from apps.website.models import Newsletter, NewsletterLog

    if not email_backend_can_send():
        raise ValueError("L'envoi est désactivé : configurez un backend email valide.")
    if newsletter.status not in ('draft', 'scheduled', 'failed'):
        raise ValueError("Cette newsletter est déjà envoyée ou en cours d'envoi.")
    claimed = Newsletter.objects.filter(pk=newsletter.pk, status=newsletter.status).update(
        status='sending', updated_at=timezone.now()
    )
    if not claimed:
        raise ValueError("Cette newsletter est déjà envoyée ou en cours d'envoi.")
    newsletter.refresh_from_db()
    successful_emails = set(newsletter.logs.filter(status='success').values_list('email', flat=True))
    subscribers = newsletter.get_active_subscribers().exclude(email__in=successful_emails)
    recipient_count = len(successful_emails) + subscribers.count()
    newsletter.recipient_count = recipient_count
    newsletter.sent_count = len(successful_emails)
    newsletter.failed_count = 0
    newsletter.save(update_fields=['recipient_count', 'sent_count', 'failed_count', 'updated_at'])
    if not recipient_count:
        newsletter.status = 'failed'
        newsletter.save(update_fields=['status', 'updated_at'])
        raise ValueError("Aucun abonné actif trouvé")

    sent_count = len(successful_emails)
    failed_count = 0

    try:
        email_config = get_email_runtime_config()
        from_email = email_config['default_from_email']
        connection = get_connection(
            host=email_config['host'],
            port=email_config['port'],
            username=email_config['username'],
            password=email_config['password'],
            use_tls=email_config['use_tls'],
            use_ssl=email_config['use_ssl'],
            timeout=email_config['timeout'],
        )

        with connection:
            for subscriber in subscribers.iterator():
                try:
                    context = {
                        'subscriber_name': subscriber.name or subscriber.email.split('@')[0],
                        'subscriber_email': subscriber.email,
                        'content_html': newsletter.content_html,
                        'newsletter_title': newsletter.title,
                        'unsubscribe_url': settings.SITE_URL.rstrip('/') + subscriber.get_unsubscribe_url(),
                    }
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
                    if msg.send(fail_silently=False) != 1:
                        raise RuntimeError("Le backend email n'a pas confirmé l'envoi.")

                    sent_count += 1
                    NewsletterLog.objects.create(
                        newsletter=newsletter,
                        subscriber=subscriber,
                        email=subscriber.email,
                        status='success',
                    )
                except Exception as exc:
                    failed_count += 1
                    NewsletterLog.objects.create(
                        newsletter=newsletter,
                        subscriber=subscriber,
                        email=subscriber.email,
                        status='failed',
                        error_message=str(exc),
                    )
    except Exception as exc:
        newsletter.sent_count = sent_count
        newsletter.failed_count = failed_count
        newsletter.sent_at = timezone.now() if (sent_count or failed_count) else None
        newsletter.status = 'failed'
        newsletter.save(update_fields=['sent_count', 'failed_count', 'sent_at', 'status', 'updated_at'])
        logger.exception('Unexpected error while sending newsletter %s: %s', newsletter.pk, exc)
        raise

    newsletter.sent_count = sent_count
    newsletter.failed_count = failed_count
    newsletter.sent_at = timezone.now()
    newsletter.status = 'sent' if failed_count == 0 else 'failed'
    newsletter.save(update_fields=['sent_count', 'failed_count', 'sent_at', 'status', 'updated_at'])

    return sent_count


def send_due_newsletters(now=None):
    """
    Envoie toutes les newsletters programmées arrivées à échéance.
    """
    from apps.website.models import Newsletter

    now = now or timezone.now()
    due_newsletters = Newsletter.objects.filter(
        status='scheduled',
        scheduled_at__isnull=False,
        scheduled_at__lte=now,
    ).order_by('scheduled_at', 'created_at')

    processed = []
    for newsletter in due_newsletters:
        try:
            sent_count = send_newsletter_to_subscribers(newsletter)
        except Exception:
            logger.exception('Could not send scheduled newsletter %s', newsletter.pk)
            newsletter.refresh_from_db()
            processed.append((newsletter, newsletter.sent_count))
            continue
        processed.append((newsletter, sent_count))

    return processed
