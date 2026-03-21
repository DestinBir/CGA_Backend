"""
Notification handlers that listen to events and send emails/create dashboard alerts.
"""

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


@receiver(new_client_event)
def on_new_client(sender, instance, **kwargs):
    """Handle new client creation event"""
    send_new_client_notification(instance)
    # TODO: Create dashboard notification for admins


@receiver(new_project_event)
def on_new_project(sender, instance, **kwargs):
    """Handle new project creation event"""
    send_new_project_notification(instance)
    # TODO: Create dashboard notification for project managers


@receiver(new_invoice_event)
def on_new_invoice(sender, instance, **kwargs):
    """Handle new invoice creation event"""
    send_new_invoice_notification(instance)
    # TODO: Create dashboard notification for finance team
