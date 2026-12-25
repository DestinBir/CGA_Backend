from django.conf import settings
from django.db import models


class DashboardLayout(models.Model):
    """Widgets a person chose, in order. No row: every widget they may see."""

    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='dashboard_layout')
    widgets = models.JSONField(default=list)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'Tableau de bord personnel'
