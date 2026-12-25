from django.conf import settings
from django.db import models


class Category(models.TextChoices):
    APPROVAL = 'approval', 'Approbations'
    DEADLINE = 'deadline', 'Échéances'
    RECRUITMENT = 'recruitment', 'Recrutement'
    PROJECT = 'project', 'Projets'
    FINANCE = 'finance', 'Finance'
    HR = 'hr', 'Ressources humaines'
    ANNOUNCEMENT = 'announcement', 'Annonces'
    GENERAL = 'general', 'Général'


class NotificationPreference(models.Model):
    """One row per user and category; a missing row means in-app only."""

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='notification_preferences')
    category = models.CharField('Catégorie', max_length=20, choices=Category.choices)
    in_app = models.BooleanField('Dans l’application', default=True)
    email = models.BooleanField('Par e-mail', default=False)

    class Meta:
        constraints = [models.UniqueConstraint(fields=['user', 'category'], name='notif_unique_preference')]
        verbose_name = 'Préférence de notification'


class SentReminder(models.Model):
    """Makes scheduled reminders idempotent: one key is sent at most once."""

    key = models.CharField(max_length=190, unique=True)
    created_at = models.DateTimeField(auto_now_add=True)
