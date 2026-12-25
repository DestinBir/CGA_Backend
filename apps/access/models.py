"""Centralised RBAC with per-user overrides, object rules and an audit trail."""
from django.conf import settings
from django.contrib.contenttypes.fields import GenericForeignKey
from django.contrib.contenttypes.models import ContentType
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Q
from django.utils import timezone

USER = settings.AUTH_USER_MODEL


class Action(models.TextChoices):
    VIEW = 'view', 'Consulter'
    CREATE = 'create', 'Créer'
    UPDATE = 'update', 'Modifier'
    DELETE = 'delete', 'Supprimer'
    APPROVE = 'approve', 'Approuver'
    REJECT = 'reject', 'Rejeter'
    EXPORT = 'export', 'Exporter'
    IMPORT = 'import', 'Importer'
    ASSIGN = 'assign', 'Affecter'
    MANAGE = 'manage', 'Gérer'


class Effect(models.TextChoices):
    GRANT = 'grant', 'Autoriser'
    DENY = 'deny', 'Refuser'


class ActiveQuerySet(models.QuerySet):
    def active(self, at=None):
        at = at or timezone.now()
        return self.filter(Q(expires_at__isnull=True) | Q(expires_at__gt=at))


class Permission(models.Model):
    codename = models.CharField('Identifiant', max_length=120, unique=True)
    name = models.CharField('Nom', max_length=200)
    module = models.CharField('Module', max_length=60, db_index=True)
    action = models.CharField('Action', max_length=20, choices=Action.choices)
    description = models.TextField('Description', blank=True)
    is_sensitive = models.BooleanField('Sensible', default=False)
    is_system = models.BooleanField('Système', default=False, editable=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['module', 'codename']
        verbose_name = 'Permission'
        verbose_name_plural = 'Permissions'

    def __str__(self):
        return f'{self.name} ({self.codename})'

    def clean(self):
        if self.codename.count('.') != 1 or not all(self.codename.split('.')):
            raise ValidationError({'codename': 'Format attendu : module.action_objet'})
        if not self.module:
            self.module = self.codename.split('.')[0]


class Role(models.Model):
    name = models.CharField('Nom', max_length=100, unique=True)
    slug = models.SlugField('Identifiant', max_length=100, unique=True)
    description = models.TextField('Description', blank=True)
    is_system = models.BooleanField('Rôle système', default=False, editable=False)
    is_active = models.BooleanField('Actif', default=True)
    permissions = models.ManyToManyField(Permission, through='RolePermission', related_name='roles')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['name']
        verbose_name = 'Rôle'
        verbose_name_plural = 'Rôles'

    def __str__(self):
        return self.name


class RolePermission(models.Model):
    role = models.ForeignKey(Role, on_delete=models.CASCADE, related_name='role_permissions')
    permission = models.ForeignKey(Permission, on_delete=models.CASCADE, related_name='role_permissions')
    granted_by = models.ForeignKey(USER, on_delete=models.SET_NULL, null=True, blank=True, related_name='+')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=['role', 'permission'], name='access_unique_role_permission')]


class UserRole(models.Model):
    """Additional roles. ``User.role`` stays the primary role."""

    user = models.ForeignKey(USER, on_delete=models.CASCADE, related_name='user_roles')
    role = models.ForeignKey(Role, on_delete=models.CASCADE, related_name='user_roles')
    expires_at = models.DateTimeField('Expire le', null=True, blank=True)
    assigned_by = models.ForeignKey(USER, on_delete=models.SET_NULL, null=True, blank=True, related_name='+')
    created_at = models.DateTimeField(auto_now_add=True)

    objects = ActiveQuerySet.as_manager()

    class Meta:
        constraints = [models.UniqueConstraint(fields=['user', 'role'], name='access_unique_user_role')]

    def __str__(self):
        return f'{self.user} → {self.role}'


class UserPermissionOverride(models.Model):
    user = models.ForeignKey(USER, on_delete=models.CASCADE, related_name='permission_overrides')
    permission = models.ForeignKey(Permission, on_delete=models.CASCADE, related_name='user_overrides')
    effect = models.CharField('Effet', max_length=10, choices=Effect.choices)
    reason = models.CharField('Motif', max_length=255, blank=True)
    expires_at = models.DateTimeField('Expire le', null=True, blank=True)
    created_by = models.ForeignKey(USER, on_delete=models.SET_NULL, null=True, blank=True, related_name='+')
    created_at = models.DateTimeField(auto_now_add=True)

    objects = ActiveQuerySet.as_manager()

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=['user', 'permission'], name='access_unique_user_permission'),
        ]

    def __str__(self):
        return f'{self.get_effect_display()} {self.permission.codename} — {self.user}'


class ObjectPermission(models.Model):
    """Grant or deny one permission on one specific record."""

    user = models.ForeignKey(USER, on_delete=models.CASCADE, related_name='object_permissions')
    permission = models.ForeignKey(Permission, on_delete=models.CASCADE, related_name='object_rules')
    content_type = models.ForeignKey(ContentType, on_delete=models.CASCADE)
    object_id = models.PositiveBigIntegerField()
    target = GenericForeignKey('content_type', 'object_id')
    effect = models.CharField('Effet', max_length=10, choices=Effect.choices, default=Effect.GRANT)
    expires_at = models.DateTimeField('Expire le', null=True, blank=True)
    created_by = models.ForeignKey(USER, on_delete=models.SET_NULL, null=True, blank=True, related_name='+')
    created_at = models.DateTimeField(auto_now_add=True)

    objects = ActiveQuerySet.as_manager()

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=['user', 'permission', 'content_type', 'object_id'], name='access_unique_object_rule'),
        ]
        indexes = [models.Index(fields=['content_type', 'object_id'], name='access_obj_target_idx')]


class AppendOnlyModel(models.Model):
    """History rows: written once, never edited or deleted through the ORM instance API."""

    class Meta:
        abstract = True

    def save(self, *args, **kwargs):
        if self.pk and not self._state.adding:
            raise ValidationError("Une entrée d'historique ne peut pas être modifiée.")
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise ValidationError("Une entrée d'historique ne peut pas être supprimée.")


class PermissionChange(AppendOnlyModel):
    actor = models.ForeignKey(USER, on_delete=models.SET_NULL, null=True, related_name='+')
    user = models.ForeignKey(USER, on_delete=models.SET_NULL, null=True, blank=True, related_name='permission_changes')
    role = models.ForeignKey(Role, on_delete=models.SET_NULL, null=True, blank=True, related_name='changes')
    summary = models.CharField(max_length=300)
    details = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ['-created_at', '-pk']

    def __str__(self):
        return self.summary


class AuditLog(AppendOnlyModel):
    actor = models.ForeignKey(USER, on_delete=models.SET_NULL, null=True, blank=True, related_name='audit_entries')
    actor_label = models.CharField(max_length=200, blank=True)
    action = models.CharField(max_length=80, db_index=True)
    module = models.CharField(max_length=60, blank=True, db_index=True)
    content_type = models.ForeignKey(ContentType, on_delete=models.SET_NULL, null=True, blank=True)
    object_id = models.CharField(max_length=64, blank=True)
    object_repr = models.CharField(max_length=255, blank=True)
    changes = models.JSONField(default=dict, blank=True)
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ['-created_at', '-pk']
        indexes = [models.Index(fields=['content_type', 'object_id'], name='access_audit_target_idx')]
        verbose_name = "Entrée d'audit"
        verbose_name_plural = "Journal d'audit"

    def __str__(self):
        return f'{self.action} — {self.object_repr}'


class AccessLog(AppendOnlyModel):
    class Event(models.TextChoices):
        LOGIN = 'login', 'Connexion'
        LOGOUT = 'logout', 'Déconnexion'
        FAILED = 'failed', 'Échec de connexion'
        DENIED = 'denied', 'Accès refusé'
        SESSION_REVOKED = 'session_revoked', 'Session révoquée'
        SUSPENDED = 'suspended', 'Compte suspendu'
        ACTIVATED = 'activated', 'Compte activé'
        TWO_FACTOR = 'two_factor', 'Double authentification'

    user = models.ForeignKey(USER, on_delete=models.SET_NULL, null=True, blank=True, related_name='access_logs')
    event = models.CharField(max_length=20, choices=Event.choices, db_index=True)
    detail = models.CharField(max_length=255, blank=True)
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    user_agent = models.CharField(max_length=300, blank=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ['-created_at', '-pk']


class UserSession(models.Model):
    user = models.ForeignKey(USER, on_delete=models.CASCADE, related_name='tracked_sessions')
    session_key = models.CharField(max_length=40, unique=True)
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    user_agent = models.CharField(max_length=300, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    last_seen_at = models.DateTimeField(default=timezone.now)
    ended_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ['-last_seen_at']

    @property
    def is_open(self):
        return self.ended_at is None


class TwoFactorDevice(models.Model):
    """TOTP authenticator. The secret is encrypted at rest."""

    user = models.OneToOneField(USER, on_delete=models.CASCADE, related_name='two_factor')
    encrypted_secret = models.BinaryField()
    confirmed_at = models.DateTimeField(null=True, blank=True)
    last_counter = models.BigIntegerField(default=0)
    recovery_hashes = models.JSONField(default=list, blank=True)  # SHA-256, removed once used
    created_at = models.DateTimeField(auto_now_add=True)

    @property
    def is_enabled(self):
        return self.confirmed_at is not None
