from django.db import models
from django.utils import timezone

STEP_TYPES = [
    ('preparation', 'Préparation'),
    ('impression', 'Impression'),
    ('decoupe', 'Découpe'),
    ('laminage', 'Laminage'),
    ('reliure', 'Reliure'),
    ('finition', 'Finition'),
    ('quality_control', 'Contrôle qualité'),
]


class ProductionStep(models.Model):
    STATUS_CHOICES = [
        ('pending', 'En attente'),
        ('in_progress', 'En cours'),
        ('done', 'Terminée'),
    ]

    order = models.ForeignKey('orders.Order', on_delete=models.CASCADE, related_name='production_steps')
    step_type = models.CharField('Étape', max_length=30, choices=STEP_TYPES)
    status = models.CharField('Statut', max_length=20, choices=STATUS_CHOICES, default='pending')
    operator = models.ForeignKey(
        'authentication.User', null=True, blank=True, on_delete=models.SET_NULL, related_name='production_steps'
    )
    start_date = models.DateTimeField('Début', blank=True, null=True)
    end_date = models.DateTimeField('Fin', blank=True, null=True)
    observations = models.TextField('Observations', blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['pk']
        verbose_name = 'Étape de production'
        verbose_name_plural = 'Étapes de production'

    def __str__(self):
        return f'{self.get_step_type_display()} — {self.order.number}'

    def start(self, user=None):
        self.status = 'in_progress'
        self.start_date = timezone.now()
        if user and not self.operator:
            self.operator = user
        self.save()

    def finish(self):
        self.status = 'done'
        self.end_date = timezone.now()
        self.save()
