"""
Signals for website app - unified job/internship application pipeline.

À la soumission d'une candidature:
    - le candidat devient automatiquement un utilisateur (liste des users),
    - il est abonné à la newsletter des annonces d'emploi,
    - un email de réception avec toutes les infos soumises lui est envoyé.

À chaque changement de statut:
    - un email de mise à jour est envoyé au candidat,
    - en cas d'acceptation, son compte devient stagiaire (role='internship')
      avec un mot de passe par défaut communiqué dans l'email d'acceptation.
"""
from django.db.models import F
from django.db.models.signals import post_save, pre_save
from django.dispatch import receiver
from django.urls import reverse

from accounts.models import User
from dashboard.models import Notification
from website.models import JobApplication, JobListing


STAFF_ROLES = ('admin', 'direction', 'project_manager', 'marketing')


@receiver(pre_save, sender=JobApplication)
def capture_status_change(sender, instance, **kwargs):
    """
    Capture the old status and job to detect changes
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
def handle_application_saved(sender, instance, created, **kwargs):
    """
    Pipeline unifié déclenché à la création et à chaque changement de statut.
    """
    from core.services.applications import process_new_application

    if created:
        # Le candidat devient un utilisateur + abonnement newsletter annonces
        try:
            process_new_application(instance)
        except Exception:
            import logging
            logging.getLogger(__name__).exception(
                'Pipeline de soumission échoué pour la candidature %s', instance.pk
            )

        _notify_staff_new_application(instance)
        _increment_application_count(instance)

        from core.notifications.email import send_job_application_received
        send_job_application_received(instance)
        return

    old_status = getattr(instance, '_old_status', None)
    new_status = instance.status

    if old_status == new_status:
        return

    # Email de mise à jour de statut (acceptation => identifiants dashboard)
    from core.notifications.email import notify_application_status_change
    notify_application_status_change(instance.pk, old_status, new_status)


def _notify_staff_new_application(application):
    recipients = User.objects.filter(is_active=True, role__in=STAFF_ROLES)
    job_label = application.job.title if application.job_id else application.desired_position
    Notification.objects.bulk_create([
        Notification(
            user=user,
            title='Nouvelle candidature',
            message=f'{application.full_name} a postulé à {job_label}.',
            notification_type='general',
            link=reverse('dashboard:job_application_detail', kwargs={'pk': application.pk}),
        )
        for user in recipients
    ])


def _increment_application_count(application):
    if application.job_id:
        JobListing.objects.filter(pk=application.job_id).update(
            application_count=F('application_count') + 1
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
    
    from core.notifications.email import notify_applicants_on_job_closed
    notify_applicants_on_job_closed(instance)
