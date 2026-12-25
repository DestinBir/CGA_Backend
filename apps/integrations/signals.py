"""Business events offered to webhooks. Payloads carry identifiers, not personal data."""
from django.db.models.signals import post_save
from django.dispatch import receiver

from apps.crm.models import Lead
from apps.products.models import Release
from apps.subscriptions.models import SubscriptionEvent, SubscriptionInvoice

from .services import emit


@receiver(post_save, sender=SubscriptionEvent)
def subscription_event(instance, created, raw=False, **kwargs):
    if raw or not created:
        return
    subscription = instance.subscription
    for start, event in (('Activé', 'activated'), ('Renouvelé', 'renewed'), ('Suspendu', 'suspended'), ('Abonnement résilié', 'cancelled'),
                         ('Fin de l’abonnement', 'cancelled')):
        if instance.summary.startswith(start):
            emit(f'subscription.{event}', {'subscription': subscription.pk, 'customer_reference': subscription.customer.external_reference,
                                           'status': subscription.status, 'period_end': str(subscription.period_end or '')},
                 subscription.plan.product)


@receiver(post_save, sender=SubscriptionInvoice)
def subscription_invoice(instance, created, raw=False, **kwargs):
    if raw or not (created or instance.status == 'paid'):
        return
    emit('invoice.issued' if created else 'invoice.paid',
         {'invoice': instance.number, 'subscription': instance.subscription_id, 'amount': str(instance.amount),
          'currency': instance.currency, 'due_date': str(instance.due_date)}, instance.subscription.plan.product)


@receiver(post_save, sender=Release)
def release_published(instance, raw=False, **kwargs):
    if not raw and instance.status == 'released':
        emit('release.published', {'product': instance.product.slug, 'version': instance.version}, instance.product)


@receiver(post_save, sender=Lead)
def lead_created(instance, created, raw=False, **kwargs):
    if created and not raw:
        emit('lead.created', {'lead': instance.pk, 'source': instance.source}, instance.product)
