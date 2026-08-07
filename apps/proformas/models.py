from django.db import models
from django.utils import timezone

from apps.settings.models import CompanySettings


class Proforma(models.Model):
    STATUS_CHOICES = [
        ('draft', 'Brouillon'),
        ('sent', 'Envoyée'),
        ('accepted', 'Acceptée'),
        ('expired', 'Expirée'),
        ('cancelled', 'Annulée'),
        ('converted', 'Convertie'),
    ]

    number = models.CharField('Numéro', max_length=30, unique=True, blank=True)
    customer = models.ForeignKey('customers.Customer', on_delete=models.CASCADE, related_name='proformas')
    quotation = models.ForeignKey(
        'quotations.Quotation', null=True, blank=True, on_delete=models.SET_NULL, related_name='proformas'
    )
    date = models.DateField('Date', default=timezone.localdate)
    valid_until = models.DateField('Valide jusqu’au', blank=True, null=True)
    status = models.CharField('Statut', max_length=20, choices=STATUS_CHOICES, default='draft')
    discount = models.DecimalField('Remise', max_digits=10, decimal_places=2, default=0, blank=True)
    notes = models.TextField('Notes', blank=True)
    created_by = models.ForeignKey(
        'authentication.User', null=True, blank=True, on_delete=models.SET_NULL, related_name='proformas'
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']
        verbose_name = 'Proforma'
        verbose_name_plural = 'Proformas'

    def __str__(self):
        return self.number or f'Proforma #{self.pk}'

    def save(self, *args, **kwargs):
        if not self.number:
            company = CompanySettings.get()
            from apps.settings.models import NumberSequence
            self.number = NumberSequence.next('proforma', company.proforma_prefix)
        super().save(*args, **kwargs)

    @property
    def subtotal(self):
        return sum(item.amount for item in self.items.all())

    @property
    def taxable(self):
        return max(self.subtotal - self.discount, 0)

    @property
    def tax_amount(self):
        rate = CompanySettings.get().tva_rate
        return self.taxable * rate / 100

    @property
    def total(self):
        return self.taxable + self.tax_amount


class ProformaItem(models.Model):
    proforma = models.ForeignKey(Proforma, on_delete=models.CASCADE, related_name='items')
    description = models.CharField('Description', max_length=255)
    quantity = models.DecimalField('Quantité', max_digits=10, decimal_places=2, default=1)
    unit_price = models.DecimalField('Prix unitaire', max_digits=10, decimal_places=2, default=0)

    class Meta:
        ordering = ['pk']

    @property
    def amount(self):
        return self.quantity * self.unit_price

    def __str__(self):
        return self.description
