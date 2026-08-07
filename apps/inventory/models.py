from django.db import models

CATEGORY_CHOICES = [
    ('paper', 'Papier'),
    ('ink', 'Encre'),
    ('glue', 'Colle'),
    ('spiral', 'Spirales'),
    ('vinyl', 'Vinyle'),
    ('banner', 'Bâches'),
    ('binding', 'Reliure'),
    ('finished', 'Produits finis'),
    ('other', 'Autre'),
]


class InventoryItem(models.Model):
    name = models.CharField('Nom', max_length=150)
    sku = models.CharField('Référence', max_length=50, blank=True)
    category = models.CharField('Catégorie', max_length=20, choices=CATEGORY_CHOICES, default='other')
    unit = models.CharField('Unité', max_length=20, default='pièce')
    quantity = models.DecimalField('Quantité', max_digits=12, decimal_places=2, default=0)
    min_quantity = models.DecimalField('Stock minimum', max_digits=12, decimal_places=2, default=0)
    cost_price = models.DecimalField('Prix d’achat', max_digits=12, decimal_places=2, default=0)
    sale_price = models.DecimalField('Prix de vente', max_digits=12, decimal_places=2, default=0)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['name']
        verbose_name = 'Article de stock'
        verbose_name_plural = 'Articles de stock'

    def __str__(self):
        return self.name

    @property
    def is_low(self):
        return self.quantity < self.min_quantity

    def stock_value(self):
        return self.quantity * self.cost_price


class StockMovement(models.Model):
    TYPES = [
        ('in', 'Entrée'),
        ('out', 'Sortie'),
        ('adjustment', 'Ajustement'),
    ]

    item = models.ForeignKey(InventoryItem, on_delete=models.CASCADE, related_name='movements')
    movement_type = models.CharField('Type', max_length=20, choices=TYPES)
    quantity = models.DecimalField('Quantité', max_digits=12, decimal_places=2)
    reason = models.CharField('Motif', max_length=255, blank=True)
    reference = models.CharField('Référence', max_length=100, blank=True)
    user = models.ForeignKey(
        'authentication.User', null=True, blank=True, on_delete=models.SET_NULL, related_name='stock_movements'
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']
        verbose_name = 'Mouvement de stock'
        verbose_name_plural = 'Mouvements de stock'

    def __str__(self):
        return f'{self.get_movement_type_display()} {self.quantity} — {self.item.name}'
