"""
Signals for status transitions that trigger side effects and notifications.
"""

from django.dispatch import receiver
from django.core.mail import send_mail
from django.template.loader import render_to_string
from django.conf import settings
from .models import status_changed
from apps.core.notifications.events import emit_status_change_event


@receiver(status_changed)
def handle_status_change_notifications(sender, instance, old_status, new_status, actor, log, **kwargs):
    """
    Emit notifications when status changes.
    This is consumed by the notifications module to send emails.
    """
    from apps.projects.models import Project
    from .enums import ProjectStatus
    
    # Emit event for notification system to consume
    emit_status_change_event(
        obj_type=sender.__name__.lower(),
        obj_id=instance.pk,
        obj_name=str(instance),
        old_status=old_status,
        new_status=new_status,
        actor=actor,
    )
    
    # Example: Handle specific transitions with side effects
    if isinstance(instance, Project):
        if new_status == ProjectStatus.COMPLETED:
            # Close open milestones
            from apps.projects.models import ProjectMilestone
            from django.utils import timezone
            ProjectMilestone.objects.filter(
                project=instance,
                completed=False
            ).update(completed=True, completed_date=timezone.now().date())
