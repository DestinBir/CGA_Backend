from django.contrib.auth.signals import user_logged_in, user_logged_out, user_login_failed
from django.contrib.auth import get_user_model
from django.db.models.signals import post_delete, post_save, pre_save
from django.dispatch import receiver
from django.utils import timezone

from apps.core.utils.ip import client_ip

from apps.notifications.models import PushDevice

from . import audit
from .models import (
    AccessLog, ObjectPermission, Permission, PermissionChange, Role, RolePermission, UserPermissionOverride, UserRole, UserSession,
)
from .context import current_actor
from .services import end_sessions, invalidate


def _changed(**kwargs):
    invalidate()


for _model in (ObjectPermission, Permission, Role, RolePermission, UserPermissionOverride, UserRole):
    post_save.connect(_changed, sender=_model, dispatch_uid=f'access.save.{_model.__name__}')
    post_delete.connect(_changed, sender=_model, dispatch_uid=f'access.delete.{_model.__name__}')


@receiver(user_logged_in, dispatch_uid='access.logged_in')
def on_login(sender, request, user, **kwargs):
    audit.log_access(AccessLog.Event.LOGIN, user)
    if request is None or not hasattr(request, 'session'):
        return
    if not request.session.session_key:
        request.session.save()
    ip = client_ip(request)
    UserSession.objects.update_or_create(session_key=request.session.session_key, defaults={
        'user': user, 'ip_address': ip, 'user_agent': request.META.get('HTTP_USER_AGENT', '')[:300],
        'last_seen_at': timezone.now(), 'ended_at': None,
    })


@receiver(user_logged_out, dispatch_uid='access.logged_out')
def on_logout(sender, request, user, **kwargs):
    if user is None:
        return
    audit.log_access(AccessLog.Event.LOGOUT, user)
    if request is not None and getattr(request, 'session', None) is not None:
        PushDevice.objects.filter(user=user, pk=request.session.get('push_device')).delete()
        UserSession.objects.filter(session_key=request.session.session_key or '').update(ended_at=timezone.now())


@receiver(user_login_failed, dispatch_uid='access.login_failed')
def on_failure(sender, credentials, request=None, **kwargs):
    # The submitted identifier is deliberately not stored: people type passwords there.
    audit.log_access(AccessLog.Event.FAILED)


@receiver(pre_save, sender=get_user_model(), dispatch_uid='access.before_user')
def remember_role(sender, instance, update_fields=None, raw=False, **kwargs):
    instance._before = None
    if instance.pk and not raw and (update_fields is None or {'role', 'is_active'} & set(update_fields)):
        instance._before = sender.objects.filter(pk=instance.pk).values('role', 'is_active').first()


@receiver(post_save, sender=get_user_model(), dispatch_uid='access.after_user')
def record_role(sender, instance, **kwargs):
    """The primary role is a permission rule like the others: keep its history."""
    before = getattr(instance, '_before', None)
    if not before:
        return
    if before['role'] != instance.role:
        labels = dict(sender.ROLE_CHOICES)
        PermissionChange.objects.create(
            actor=current_actor().user, user=instance, details={'role': [before['role'], instance.role]},
            summary=f"Rôle principal : {labels.get(before['role'], before['role'])} → {instance.get_role_display()}")
    if before['is_active'] and not instance.is_active:
        end_sessions(instance)
