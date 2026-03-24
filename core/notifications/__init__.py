"""
Notifications module for email and event handling.
"""

from .email import (
    send_email_with_template,
    send_new_client_notification,
    send_new_project_notification,
    send_new_invoice_notification,
    send_newsletter_confirmation,
    notify_newsletter_system,
    send_contact_form_confirmation,
    notify_contact_received,
    send_newsletter_to_subscribers,
    send_due_newsletters,
)
from .events import (
    emit_new_client_event,
    emit_new_project_event,
    emit_new_invoice_event,
)

__all__ = [
    'send_email_with_template',
    'send_new_client_notification',
    'send_new_project_notification',
    'send_new_invoice_notification',
    'send_newsletter_confirmation',
    'notify_newsletter_system',
    'send_contact_form_confirmation',
    'notify_contact_received',
    'send_newsletter_to_subscribers',
    'send_due_newsletters',
    'emit_new_client_event',
    'emit_new_project_event',
    'emit_new_invoice_event',
]
