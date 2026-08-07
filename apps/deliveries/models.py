from django.db import models
from django.utils import timezone

from apps.settings.models import CompanySettings


class Delivery(models.Model):
    STATUS_CHOICES = [
        ('planned', 'Planifiée'),
        ('in_transit', 'En cours de livraison'),
        ('delivered', 'Livrée'),
        ('confirmed', 'Confirmée'),
    ]

    number = models.CharField('Numéro', max_length=30, unique=True, blank=True)
    order = models.ForeignKey('orders.Order', on_delete=models.CASCADE, related_name='deliveries')
    customer = models.ForeignKey('customers.Customer', on_delete=models.CASCADE, related_name='deliveries')
    address = models.CharField('Adresse', max_length=255, blank=True)
    deliverer = models.ForeignKey(
        'authentication.User', null=True, blank=True, on_delete=models.SET_NULL, related_name='deliveries'
    )
    date = models.DateField('Date', default=timezone.localdate)
    time = models.TimeField('Heure', blank=True, null=True)
    status = models.CharField('Statut', max_length=20, choices=STATUS_CHOICES, default='planned')
    signature = models.CharField('Signature', max_length=100, blank=True)
    notes = models.TextField('Notes', blank=True)
    created_by = models.ForeignKey(
        'authentication.User', null=True, blank=True, on_delete=models.SET_NULL, related_name='created_deliveries'
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']
        verbose_name = 'Livraison'
        verbose_name_plural = 'Livraisons'

    def __str__(self):
        return self.number or f'Livraison #{self.pk}'

    def save(self, *args, **kwargs):
        if not self.number:
            company = CompanySettings.get()
            from apps.settings.models import NumberSequence
            self.number = NumberSequence.next('delivery', company.delivery_prefix)
        super().save(*args, **kwargs)
