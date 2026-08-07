from django.db import models
from django.utils import timezone

from apps.settings.models import CompanySettings


class Invoice(models.Model):
    STATUS_CHOICES = [
        ('draft', 'Brouillon'),
        ('sent', 'Envoyée'),
        ('paid', 'Payée'),
        ('cancelled', 'Annulée'),
    ]

    number = models.CharField('Numéro', max_length=30, unique=True, blank=True)
    customer = models.ForeignKey('customers.Customer', on_delete=models.CASCADE, related_name='invoices')
    order = models.ForeignKey(
        'orders.Order', null=True, blank=True, on_delete=models.SET_NULL, related_name='invoices'
    )
    proforma = models.ForeignKey(
        'proformas.Proforma', null=True, blank=True, on_delete=models.SET_NULL, related_name='invoices'
    )
    issue_date = models.DateField('Date d’émission', default=timezone.localdate)
    due_date = models.DateField('Échéance', blank=True, null=True)
    status = models.CharField('Statut', max_length=20, choices=STATUS_CHOICES, default='draft')
    discount = models.DecimalField('Remise', max_digits=10, decimal_places=2, default=0, blank=True)
    notes = models.TextField('Notes', blank=True)
    created_by = models.ForeignKey(
        'authentication.User', null=True, blank=True, on_delete=models.SET_NULL, related_name='created_invoices'
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']
        verbose_name = 'Facture'
        verbose_name_plural = 'Factures'

    def __str__(self):
        return self.number or f'Facture #{self.pk}'

    def save(self, *args, **kwargs):
        if not self.number:
            company = CompanySettings.get()
            from apps.settings.models import NumberSequence
            self.number = NumberSequence.next('invoice', company.invoice_prefix)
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

    @property
    def paid_amount(self):
        return sum(p.amount for p in self.payments.all())

    @property
    def balance(self):
        return max(self.total - self.paid_amount, 0)

    @property
    def is_paid(self):
        return self.balance <= 0


class InvoiceItem(models.Model):
    invoice = models.ForeignKey(Invoice, on_delete=models.CASCADE, related_name='items')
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
