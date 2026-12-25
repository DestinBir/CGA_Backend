from django.db.models.signals import post_save
from django.dispatch import receiver

from apps.website.models import JobApplication

from .services import ensure_candidacy


@receiver(post_save, sender=JobApplication, dispatch_uid='recruitment.follow_application')
def follow_application(sender, instance, raw=False, **kwargs):
    if not raw:
        ensure_candidacy(instance)
