from django.db import models


class DemoRecord(models.Model):
    """Which rows the demonstration command created, so that removal never guesses."""

    model = models.CharField(max_length=120)
    object_pk = models.CharField(max_length=64)

    class Meta:
        verbose_name = 'Ligne de démonstration'
        verbose_name_plural = 'Lignes de démonstration'
        constraints = [models.UniqueConstraint(fields=['model', 'object_pk'], name='erp_unique_demo_record')]

    def __str__(self):
        return f'{self.model} {self.object_pk}'
