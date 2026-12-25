from django.db.models.signals import post_save
from django.dispatch import receiver

from apps.website.models import Contact, Quote

from .services import lead_from_contact, lead_from_quote


@receiver(post_save, sender=Contact)
def contact_received(instance, created, raw=False, **kwargs):
    if created and not raw:
        lead_from_contact(instance)


@receiver(post_save, sender=Quote)
def quote_received(instance, created, raw=False, **kwargs):
    if created and not raw:
        lead_from_quote(instance)
