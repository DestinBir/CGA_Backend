import hashlib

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
    MESSAGE = 'message', 'Messagerie'
    GENERAL = 'general', 'Général'


class NotificationPreference(models.Model):
    """One row per user and category; a missing row means in-app and on registered devices."""

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='notification_preferences')
    category = models.CharField('Catégorie', max_length=20, choices=Category.choices)
    in_app = models.BooleanField('Dans l’application', default=True)
    email = models.BooleanField('Par e-mail', default=False)
    push = models.BooleanField('Sur mes appareils', default=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=['user', 'category'], name='notif_unique_preference')]
        verbose_name = 'Préférence de notification'


class PushDevice(models.Model):
    """A browser that agreed to show our notifications, even with the site closed."""

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='push_devices')
    digest = models.CharField(max_length=64, unique=True, editable=False)      # MySQL cannot index the full address
    endpoint = models.TextField('Adresse')
    p256dh = models.CharField(max_length=100)
    auth = models.CharField(max_length=40)
    label = models.CharField('Appareil', max_length=100)
    created_at = models.DateTimeField('Ajouté le', auto_now_add=True)
    last_sent_at = models.DateTimeField('Dernier envoi', null=True, blank=True)

    class Meta:
        ordering = ['-created_at', '-pk']
        verbose_name = 'Appareil notifié'
        verbose_name_plural = 'Appareils notifiés'

    def __str__(self):
        return self.label

    @staticmethod
    def digest_of(endpoint):
        return hashlib.sha256(endpoint.encode()).hexdigest()


class SentReminder(models.Model):
    """Makes scheduled reminders idempotent: one key is sent at most once."""

    key = models.CharField(max_length=190, unique=True)
    created_at = models.DateTimeField(auto_now_add=True)
