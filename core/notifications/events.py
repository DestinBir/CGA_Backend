"""
Event emitters for notifications and status changes.
These trigger email notifications and dashboard alerts.
"""

from django.dispatch import Signal

# Custom signals
status_change_event = Signal()
new_client_event = Signal()
new_project_event = Signal()
new_invoice_event = Signal()


def emit_status_change_event(obj_type, obj_id, obj_name, old_status, new_status, actor=None):
    """Emit status change event"""
    status_change_event.send(
        sender=None,
        obj_type=obj_type,
        obj_id=obj_id,
        obj_name=obj_name,
        old_status=old_status,
        new_status=new_status,
        actor=actor,
    )


def emit_new_client_event(client):
    """Emit new client event"""
    new_client_event.send(sender=client.__class__, instance=client)


def emit_new_project_event(project):
    """Emit new project event"""
    new_project_event.send(sender=project.__class__, instance=project)


def emit_new_invoice_event(invoice):
    """Emit new invoice event"""
    new_invoice_event.send(sender=invoice.__class__, instance=invoice)
