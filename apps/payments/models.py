from django.db import models
from django.utils import timezone

from apps.settings.models import CompanySettings


class Payment(models.Model):
    METHOD_CHOICES = [
        ('cash', 'Cash'),
        ('mobile_money', 'Mobile Money'),
        ('bank', 'Banque'),
    ]

    number = models.CharField('Numéro', max_length=30, unique=True, blank=True)
    invoice = models.ForeignKey('invoices.Invoice', on_delete=models.CASCADE, related_name='payments')
    customer = models.ForeignKey('customers.Customer', on_delete=models.CASCADE, related_name='payments')
    method = models.CharField('Mode', max_length=20, choices=METHOD_CHOICES, default='cash')
    amount = models.DecimalField('Montant', max_digits=12, decimal_places=2)
    date = models.DateField('Date', default=timezone.localdate)
    reference = models.CharField('Référence', max_length=100, blank=True)
    received_by = models.ForeignKey(
        'authentication.User', null=True, blank=True, on_delete=models.SET_NULL, related_name='received_payments'
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']
        verbose_name = 'Paiement'
        verbose_name_plural = 'Paiements'

    def __str__(self):
        return self.number or f'Paiement #{self.pk}'

    def save(self, *args, **kwargs):
        if not self.number:
            company = CompanySettings.get()
            from apps.settings.models import NumberSequence
            self.number = NumberSequence.next('payment', company.payment_prefix)
        super().save(*args, **kwargs)

    @property
    def balance_after(self):
        return max(self.invoice.balance, 0)
