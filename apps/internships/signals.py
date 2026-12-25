from django.db.models.signals import post_save
from django.dispatch import receiver
from django.urls import reverse

from apps.accounts.models import User
from apps.dashboard.models import Notification
from apps.website.models import JobApplication

from .models import Certificate, Intern


@receiver(post_save, sender=JobApplication)
def notify_application_status(sender, instance, created, **kwargs):
    if created or instance.application_type != 'internship':
        return
    if instance.status in {'accepted', 'rejected', 'interview'} and instance.applicant:
        Notification.objects.create(
            user=instance.applicant,
            title='Mise à jour de candidature',
            message=f'Votre candidature pour {instance.internship.title} est maintenant: {instance.get_status_display()}.',
            notification_type='general',
            link=reverse('internships:applicant_dashboard'),
        )


@receiver(post_save, sender=Intern)
def generate_certificate_for_completed_intern(sender, instance, created, **kwargs):
    if instance.status != 'completed':
        return
    certificate, cert_created = Certificate.objects.get_or_create(
        intern=instance,
        defaults={'created_by': instance.updated_by, 'updated_by': instance.updated_by},
    )
    if cert_created and instance.user:
        Notification.objects.create(
            user=instance.user,
            title='Certificat généré',
            message=f'Votre certificat pour {instance.internship.title} est disponible.',
            notification_type='general',
            link=reverse('internships:applicant_dashboard'),
        )


@receiver(post_save, sender=Certificate)
def notify_staff_certificate_generated(sender, instance, created, **kwargs):
    if not created:
        return
    recipients = User.objects.filter(is_active=True, role__in=('admin', 'direction', 'project_manager'))
    Notification.objects.bulk_create([
        Notification(
            user=user,
            title='Certificat généré',
            message=f'Certificat {instance.certificate_number} généré pour {instance.intern.full_name}.',
            notification_type='general',
            link=reverse('internships:dashboard_certificate_detail', kwargs={'uuid': instance.uuid}),
        )
        for user in recipients
    ])
