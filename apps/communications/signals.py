from django.db.models.signals import post_save, pre_save
from django.dispatch import receiver

from apps.access.context import current_actor
from apps.website.models import NewsletterSubscription

from .models import ConsentRecord


@receiver(pre_save, sender=NewsletterSubscription)
def remember(instance, **kwargs):
    instance._status_before = NewsletterSubscription.objects.filter(pk=instance.pk).values_list('status', flat=True).first() if instance.pk else None


@receiver(post_save, sender=NewsletterSubscription)
def keep_proof(instance, raw=False, **kwargs):
    if not raw and instance.status != getattr(instance, '_status_before', None):
        ConsentRecord.objects.create(email=instance.email, status=instance.status, source=instance.source, ip_address=current_actor().ip)
