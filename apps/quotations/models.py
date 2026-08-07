from django.db import models
from django.utils import timezone

from apps.settings.models import CompanySettings


class Quotation(models.Model):
    STATUS_CHOICES = [
        ('draft', 'Brouillon'),
        ('sent', 'Envoyé'),
        ('accepted', 'Accepté'),
        ('refused', 'Refusé'),
        ('expired', 'Expiré'),
        ('converted', 'Converti'),
    ]

    number = models.CharField('Numéro', max_length=30, unique=True, blank=True)
    customer = models.ForeignKey('customers.Customer', on_delete=models.CASCADE, related_name='quotations')
    date = models.DateField('Date', default=timezone.localdate)
    valid_until = models.DateField('Valide jusqu’au', blank=True, null=True)
    status = models.CharField('Statut', max_length=20, choices=STATUS_CHOICES, default='draft')
    discount = models.DecimalField('Remise', max_digits=10, decimal_places=2, default=0, blank=True)
    notes = models.TextField('Notes', blank=True)
    created_by = models.ForeignKey(
        'authentication.User', null=True, blank=True, on_delete=models.SET_NULL, related_name='quotations'
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']
        verbose_name = 'Devis'
        verbose_name_plural = 'Devis'

    def __str__(self):
        return self.number or f'Devis #{self.pk}'

    def save(self, *args, **kwargs):
        if not self.number:
            company = CompanySettings.get()
            from apps.settings.models import NumberSequence
            self.number = NumberSequence.next('quotation', company.quote_prefix)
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


class QuotationItem(models.Model):
    quotation = models.ForeignKey(Quotation, on_delete=models.CASCADE, related_name='items')
    description = models.CharField('Description', max_length=255)
    quantity = models.DecimalField('Quantité', max_digits=10, decimal_places=2, default=1)
    unit_price = models.DecimalField('Prix unitaire', max_digits=10, decimal_places=2, default=0)

    class Meta:
        ordering = ['pk']
        verbose_name = 'Ligne de devis'
        verbose_name_plural = 'Lignes de devis'

    @property
    def amount(self):
        return self.quantity * self.unit_price

    def __str__(self):
        return self.description


class QuotationFile(models.Model):
    quotation = models.ForeignKey(Quotation, on_delete=models.CASCADE, related_name='files')
    file = models.FileField('Fichier', upload_to='quotations/')
    name = models.CharField('Nom', max_length=255, blank=True)
    uploaded_at = models.DateTimeField(auto_now_add=True)

    def save(self, *args, **kwargs):
        if not self.name:
            self.name = self.file.name.split('/')[-1]
        super().save(*args, **kwargs)

    def __str__(self):
        return self.name
