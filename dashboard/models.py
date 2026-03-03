from django.db import models
from django.utils.translation import gettext_lazy as _
from django.utils import timezone

class DashboardWidget(models.Model):
    """
    Configuration des widgets du dashboard
    """
    user = models.ForeignKey('accounts.User', on_delete=models.CASCADE, related_name='dashboard_widgets')
    widget_type = models.CharField(max_length=50)  # 'revenue', 'projects', 'clients', etc.
    order = models.IntegerField(default=0)
    is_visible = models.BooleanField(default=True)
    
    class Meta:
        ordering = ['order']
        unique_together = ['user', 'widget_type']
    
    def __str__(self):
        return f"{self.user.username} - {self.widget_type}"


class Notification(models.Model):
    """
    Notifications internes
    """
    NOTIFICATION_TYPE = [
        ('project_deadline', 'Date limite projet'),
        ('payment_received', 'Paiement reçu'),
        ('project_overdue', 'Projet en retard'),
        ('budget_exceeded', 'Budget dépassé'),
        ('new_client', 'Nouveau client'),
        ('general', 'Général'),
    ]
    
    user = models.ForeignKey('accounts.User', on_delete=models.CASCADE, related_name='notifications')
    title = models.CharField(max_length=200)
    message = models.TextField()
    notification_type = models.CharField(max_length=50, choices=NOTIFICATION_TYPE)
    is_read = models.BooleanField(default=False)
    link = models.CharField(max_length=200, blank=True, help_text='Lien vers la page concernée')
    created_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        ordering = ['-created_at']
    
    def __str__(self):
        return f"{self.user.username} - {self.title}"


class ActivityLog(models.Model):
    """
    Journal d'activité pour l'audit
    """
    user = models.ForeignKey('accounts.User', on_delete=models.SET_NULL, null=True)
    action = models.CharField(max_length=100)
    description = models.TextField()
    ip_address = models.GenericIPAddressField(blank=True, null=True)
    timestamp = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        ordering = ['-timestamp']
    
    def __str__(self):
        return f"{self.user.username if self.user else 'Anonyme'} - {self.action}"
