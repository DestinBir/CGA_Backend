from django.db.models.signals import post_delete, post_save, pre_delete
from django.dispatch import receiver

from apps.finance.models import Expense, Invoice, InvoiceLineItem, Payment, Transaction

from .documents import schedule
from .models import JournalEntry, JournalLine


@receiver(pre_delete, sender=JournalEntry)
def protect_entry(instance, **kwargs):
    instance._assert_mutable()


@receiver(pre_delete, sender=JournalLine)
def protect_line(instance, **kwargs):
    instance.entry._assert_mutable()


@receiver([post_save, post_delete], sender=Invoice)
@receiver([post_save, post_delete], sender=Payment)
@receiver([post_save, post_delete], sender=Expense)
@receiver([post_save, post_delete], sender=Transaction)
def document_changed(sender, instance, raw=False, **kwargs):
    if not raw:
        schedule(sender, instance.pk)


@receiver([post_save, post_delete], sender=InvoiceLineItem)
def invoice_line_changed(sender, instance, raw=False, **kwargs):
    if not raw:
        schedule(Invoice, instance.invoice_id)
