from django.db import models
from django.utils import timezone

from apps.settings.models import CompanySettings


class Order(models.Model):
    STATUS_CHOICES = [
        ('draft', 'Brouillon'),
        ('pending', 'En attente'),
        ('validated', 'Validée'),
        ('in_production', 'En production'),
        ('quality_control', 'Contrôle qualité'),
        ('ready', 'Prête'),
        ('delivered', 'Livrée'),
        ('completed', 'Terminée'),
        ('cancelled', 'Annulée'),
    ]
    PRIORITY_CHOICES = [
        ('low', 'Basse'),
        ('medium', 'Moyenne'),
        ('high', 'Haute'),
        ('urgent', 'Urgente'),
    ]

    number = models.CharField('Numéro', max_length=30, unique=True, blank=True)
    customer = models.ForeignKey('customers.Customer', on_delete=models.CASCADE, related_name='orders')
    quotation = models.ForeignKey(
        'quotations.Quotation', null=True, blank=True, on_delete=models.SET_NULL, related_name='orders'
    )
    proforma = models.ForeignKey(
        'proformas.Proforma', null=True, blank=True, on_delete=models.SET_NULL, related_name='orders'
    )
    status = models.CharField('Statut', max_length=20, choices=STATUS_CHOICES, default='draft')
    priority = models.CharField('Priorité', max_length=10, choices=PRIORITY_CHOICES, default='medium')
    responsible = models.ForeignKey(
        'authentication.User', null=True, blank=True, on_delete=models.SET_NULL, related_name='responsible_orders'
    )
    date = models.DateField('Date', default=timezone.localdate)
    due_date = models.DateField('Échéance', blank=True, null=True)
    discount = models.DecimalField('Remise', max_digits=10, decimal_places=2, default=0, blank=True)
    notes = models.TextField('Notes', blank=True)
    created_by = models.ForeignKey(
        'authentication.User', null=True, blank=True, on_delete=models.SET_NULL, related_name='created_orders'
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']
        verbose_name = 'Commande'
        verbose_name_plural = 'Commandes'

    def __str__(self):
        return self.number or f'Commande #{self.pk}'

    def save(self, *args, **kwargs):
        if not self.number:
            company = CompanySettings.get()
            from apps.settings.models import NumberSequence
            self.number = NumberSequence.next('order', company.order_prefix)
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
    def progress_percent(self):
        progress = {
            'draft': 0, 'pending': 10, 'validated': 20, 'in_production': 45,
            'quality_control': 70, 'ready': 85, 'delivered': 95, 'completed': 100,
        }
        return progress.get(self.status, 0)


class OrderItem(models.Model):
    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name='items')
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


class OrderFile(models.Model):
    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name='files')
    file = models.FileField('Fichier', upload_to='orders/')
    name = models.CharField('Nom', max_length=255, blank=True)
    uploaded_at = models.DateTimeField(auto_now_add=True)

    def save(self, *args, **kwargs):
        if not self.name:
            self.name = self.file.name.split('/')[-1]
        super().save(*args, **kwargs)

    def __str__(self):
        return self.name
