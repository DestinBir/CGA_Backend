from django.db import models
from django.utils import timezone
from django.urls import Resolver404, resolve, reverse


class Visite(models.Model):
    session_key = models.CharField(max_length=40, db_index=True)
    page_url = models.CharField(max_length=255)
    date_visite = models.DateTimeField(auto_now_add=True)
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    country = models.CharField(max_length=100, blank=True, default='')
    country_code = models.CharField(max_length=3, blank=True, default='')

    class Meta:
        ordering = ['-date_visite']
        verbose_name = 'Visite'
        verbose_name_plural = 'Visites'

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


class NotificationQuerySet(models.QuerySet):
    """Whichever module writes a notification, the person's devices are alerted too."""

    def create(self, **kwargs):
        from apps.notifications.services import push_rows

        row = super().create(**kwargs)
        push_rows([row])
        return row

    def bulk_create(self, objs, *args, push=True, **kwargs):
        from apps.notifications.services import push_rows

        rows = super().bulk_create(objs, *args, **kwargs)
        if push:
            push_rows(rows)
        return rows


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

    objects = NotificationQuerySet.as_manager()
    
    class Meta:
        ordering = ['-created_at']
    
    def __str__(self):
        return f"{self.user.username} - {self.title}"

    @property
    def dashboard_link(self):
        if self.title == 'Certificat généré' and self.link.startswith('/certificate/verify/'):
            try:
                match = resolve(self.link)
            except Resolver404:
                return self.link
            if match.view_name == 'internships:certificate_verify_result':
                return reverse('internships:dashboard_certificate_detail', kwargs=match.kwargs)
        return self.link


class Conversation(models.Model):
    subject = models.CharField(max_length=200, blank=True)
    participants = models.ManyToManyField('accounts.User', related_name='conversations')
    created_by = models.ForeignKey(
        'accounts.User',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='created_conversations',
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-updated_at']
        verbose_name = 'Conversation'
        verbose_name_plural = 'Conversations'

    @property
    def last_message(self):
        return self.messages.select_related('sender').order_by('-created_at').first()

    @property
    def unread(self):
        return self.messages.filter(is_read=False).exclude(sender=self.created_by).count()

    def __str__(self):
        return self.subject or f'Conversation {self.pk}'


class Message(models.Model):
    conversation = models.ForeignKey(Conversation, on_delete=models.CASCADE, related_name='messages')
    sender = models.ForeignKey('accounts.User', on_delete=models.CASCADE, related_name='sent_messages')
    body = models.TextField()
    is_read = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['created_at']
        verbose_name = 'Message'
        verbose_name_plural = 'Messages'

    def save(self, *args, **kwargs):
        super().save(*args, **kwargs)
        Conversation.objects.filter(pk=self.conversation_id).update(updated_at=timezone.now())

    def __str__(self):
        return f'{self.sender} - {self.created_at:%d/%m/%Y %H:%M}'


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


class SecurityEvent(models.Model):
    class Kind(models.TextChoices):
        LOGIN_SUCCESS = 'login_success', 'Connexion réussie'
        LOGIN_FAILURE = 'login_failure', 'Échec de connexion'
        LOGIN_BLOCKED = 'login_blocked', 'Connexion bloquée'
        ACCESS_DENIED = 'access_denied', 'Accès refusé'

    kind = models.CharField(max_length=20, choices=Kind.choices, db_index=True)
    user = models.ForeignKey('accounts.User', on_delete=models.SET_NULL, null=True, blank=True)
    ip_address = models.GenericIPAddressField(null=True, blank=True, db_index=True)
    timestamp = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ['-timestamp', '-pk']


class LoginIPState(models.Model):
    ip_address = models.GenericIPAddressField(unique=True)
    failures = models.PositiveIntegerField(default=0)
    window_started_at = models.DateTimeField()
    blocked_until = models.DateTimeField(null=True, blank=True)


class TeamReportHistory(models.Model):
    """Historique des rapports d'équipe envoyés par email."""

    REPORT_TYPE_CHOICES = [
        ('daily', 'Rapport quotidien'),
        ('weekly', 'Rapport hebdomadaire'),
    ]

    report_type = models.CharField(max_length=20, choices=REPORT_TYPE_CHOICES)
    title = models.CharField(max_length=200)
    period_start = models.DateTimeField()
    period_end = models.DateTimeField()
    payload = models.JSONField(default=dict, blank=True)
    recipient_count = models.PositiveIntegerField(default=0)
    sent_count = models.PositiveIntegerField(default=0)
    failed_count = models.PositiveIntegerField(default=0)
    sent_at = models.DateTimeField(null=True, blank=True)
    reviewed_at = models.DateTimeField(null=True, blank=True)
    reviewed_by = models.ForeignKey(
        'accounts.User',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='reviewed_team_reports',
    )
    review_notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']
        verbose_name = 'Historique rapport équipe'
        verbose_name_plural = 'Historiques des rapports équipe'

    def __str__(self):
        return f"{self.get_report_type_display()} - {self.title}"

    @property
    def is_reviewed(self):
        return self.reviewed_at is not None
