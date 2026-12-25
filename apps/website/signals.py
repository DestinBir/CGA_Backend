"""
Signals for website app - handles job application notifications
"""
from django.db.models.signals import post_save, pre_save
from django.dispatch import receiver
from django.core.mail import send_mail

from apps.website.models import JobApplication, JobListing


@receiver(pre_save, sender=JobApplication)
def capture_status_change(sender, instance, **kwargs):
    """
    Capture the old status to detect if it has changed
    """
    if instance.pk:
        try:
            old_instance = JobApplication.objects.get(pk=instance.pk)
            instance._old_status = old_instance.status
        except JobApplication.DoesNotExist:
            instance._old_status = None
    else:
        instance._old_status = None


@receiver(post_save, sender=JobApplication)
def notify_applicant_on_decision(sender, instance, created, **kwargs):
    """
    Send email notification to applicant when status changes to accepted or rejected
    """
    if created:
        return
    
    old_status = getattr(instance, '_old_status', None)
    new_status = instance.status
    
    # Only send if status changed to accepted or rejected
    if old_status == new_status:
        return
    
    if new_status in ['accepted', 'rejected']:
        from apps.core.notifications.email import send_application_decision
        send_application_decision(
            application=instance,
            decision=new_status,
            # ``notes`` is internal and must never reach the candidate.
            feedback=getattr(instance, '_decision_feedback', '')
        )


@receiver(pre_save, sender=JobListing)
def capture_job_status_change(sender, instance, **kwargs):
    """
    Capture the old status of job listing to detect if it changed to closed
    """
    if instance.pk:
        try:
            old_instance = JobListing.objects.get(pk=instance.pk)
            instance._old_job_status = old_instance.status
        except JobListing.DoesNotExist:
            instance._old_job_status = None
    else:
        instance._old_job_status = None


@receiver(post_save, sender=JobListing)
def notify_applicants_on_job_closed(sender, instance, created, **kwargs):
    """
    Notify all applicants when a job listing is closed
    """
    if created:
        return
    
    old_status = getattr(instance, '_old_job_status', None)
    new_status = instance.status
    
    # Only send if status changed to closed
    if new_status != 'closed' or old_status == new_status:
        return
    
    from apps.core.notifications.email import notify_applicants_on_job_closed
    notify_applicants_on_job_closed(instance)
