"""
Centralized email and notification utilities.
All email sending should go through here for consistent formatting and tracking.
"""

from django.core.mail import send_mail, EmailMultiAlternatives, get_connection
from django.template.loader import render_to_string
from django.utils.html import strip_tags
from django.conf import settings
from django.utils import timezone
from django.db import transaction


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
    from_email = from_email or settings.DEFAULT_FROM_EMAIL
    
    if template_name and context:
        html_message = render_to_string(f'emails/{template_name}', context)
    
    if html_message:
        text_message = strip_tags(html_message)
        msg = EmailMultiAlternatives(
            subject=subject,
            body=text_message,
            from_email=from_email,
            to=recipient_list,
        )
        msg.attach_alternative(html_message, 'text/html')
        return msg.send(fail_silently=fail_silently)
    
    # Fallback to simple email
    return send_mail(
        subject,
        '',  # No message body; template should be used
        from_email,
        recipient_list,
        fail_silently=fail_silently,
    )


def send_new_client_notification(client):
    """Send notification when new client is created"""
    info_email = getattr(settings, 'INFO_EMAIL', settings.DEFAULT_FROM_EMAIL)
    
    send_email_with_template(
        subject=f'[CGA] New Client: {client.name}',
        recipient_list=[info_email],
        template_name='new_client.html',
        context={
            'client': client,
            'dashboard_url': getattr(settings, 'DASHBOARD_URL', 'http://localhost:8000/dashboard/'),
        },
    )


def send_new_project_notification(project):
    """Send notification when new project is created"""
    info_email = getattr(settings, 'INFO_EMAIL', settings.DEFAULT_FROM_EMAIL)
    
    send_email_with_template(
        subject=f'[CGA] New Project: {project.name}',
        recipient_list=[info_email],
        template_name='new_project.html',
        context={
            'project': project,
            'client': project.client,
            'dashboard_url': getattr(settings, 'DASHBOARD_URL', 'http://localhost:8000/dashboard/'),
        },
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
        },
    )


def send_newsletter_confirmation(email):
    """Send confirmation email to newsletter subscriber"""
    send_email_with_template(
        subject='Bienvenue à la CGA Newsletter / Welcome to CGA Newsletter',
        recipient_list=[email],
        template_name='newsletter_confirmation.html',
        context={'email': email},
    )


def notify_newsletter_system(email, name=''):
    """Notify newsletter system of new subscription"""
    newsletter_email = getattr(settings, 'NEWSLETTER_EMAIL', settings.DEFAULT_FROM_EMAIL)
    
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
    info_email = getattr(settings, 'INFO_EMAIL', settings.DEFAULT_FROM_EMAIL)
    
    send_email_with_template(
        subject=f'[Contact] New message from {contact_message.name}',
        recipient_list=[info_email],
        template_name='contact_admin_notification.html',
        context={
            'message': contact_message,
            'dashboard_url': getattr(settings, 'DASHBOARD_URL', 'http://localhost:8000/dashboard/'),
        },
    )


def send_newsletter_to_subscribers(newsletter):
    """
    Envoie une newsletter à tous les abonnés actifs
    
    Args:
        newsletter: Instance Newsletter à envoyer
    """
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
    newsletter.sent_at = None
    newsletter.save(update_fields=['status', 'recipient_count', 'sent_count', 'failed_count', 'sent_at', 'updated_at'])

    from_email = settings.DEFAULT_FROM_EMAIL
    connection = get_connection()
    sent_count = 0
    failed_count = 0

    with connection:
        for subscriber in subscribers.iterator():
            try:
                context = {
                    'subscriber_name': subscriber.name or subscriber.email.split('@')[0],
                    'subscriber_email': subscriber.email,
                    'content_html': newsletter.content_html,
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
                msg.send(fail_silently=False)

                sent_count += 1
                NewsletterLog.objects.create(
                    newsletter=newsletter,
                    email=subscriber.email,
                    status='success',
                )
            except Exception as exc:
                failed_count += 1
                NewsletterLog.objects.create(
                    newsletter=newsletter,
                    email=subscriber.email,
                    status='failed',
                    error_message=str(exc),
                )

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
            sent_count = send_newsletter_to_subscribers(locked_newsletter)
            processed.append((locked_newsletter, sent_count))

    return processed
