"""
Notification handlers that listen to events and send emails/create dashboard alerts.
"""

import logging

from django.dispatch import receiver
from .events import (
    new_client_event,
    new_project_event,
    new_invoice_event,
)
from .email import (
    send_new_client_notification,
    send_new_project_notification,
    send_new_invoice_notification,
)

logger = logging.getLogger(__name__)


def create_dashboard_notifications(users, title, message, notification_type='general', link=''):
    """Create internal dashboard notifications for the given users."""
    from apps.dashboard.models import Notification

    notifications = [
        Notification(
            user=user,
            title=title,
            message=message,
            notification_type=notification_type,
            link=link,
        )
        for user in users
        if user and user.is_active
    ]
    if notifications:
        Notification.objects.bulk_create(notifications)
    return len(notifications)


def users_for_roles(*roles):
    from apps.accounts.models import User

    return User.objects.filter(is_active=True, role__in=roles).distinct()


@receiver(new_client_event)
def on_new_client(sender, instance, **kwargs):
    """Handle new client creation event"""
    try:
        send_new_client_notification(instance)
    except Exception:
        logger.exception('Failed to send new client email notification for client %s', instance.pk)
    create_dashboard_notifications(
        users_for_roles('admin', 'direction', 'marketing', 'project_manager', 'finance'),
        title=f'Nouveau client: {instance.name}',
        message=f'{instance.name} a été ajouté au CRM.',
        notification_type='new_client',
        link=f'/dashboard/clients/{instance.pk}/',
    )


@receiver(new_project_event)
def on_new_project(sender, instance, **kwargs):
    """Handle new project creation event"""
    try:
        send_new_project_notification(instance)
    except Exception:
        logger.exception('Failed to send new project email notification for project %s', instance.pk)
    recipients = users_for_roles('admin', 'direction', 'project_manager')
    if instance.project_manager_id:
        recipients = recipients | users_for_roles(instance.project_manager.role).filter(pk=instance.project_manager_id)
    create_dashboard_notifications(
        recipients.distinct(),
        title=f'Nouveau projet: {instance.name}',
        message=f'Projet créé pour {instance.client.name}.',
        notification_type='general',
        link=f'/dashboard/projects/{instance.pk}/',
    )


@receiver(new_invoice_event)
def on_new_invoice(sender, instance, **kwargs):
    """Handle new invoice creation event"""
    try:
        send_new_invoice_notification(instance)
    except Exception:
        logger.exception('Failed to send new invoice email notification for invoice %s', instance.pk)
    create_dashboard_notifications(
        users_for_roles('admin', 'direction', 'finance'),
        title=f'Nouvelle facture: {instance.invoice_number or instance.pk}',
        message=f'Facture créée pour {instance.client.name}.',
        notification_type='general',
        link=f'/dashboard/finance/invoices/{instance.pk}/',
    )
