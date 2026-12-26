"""Permission resolution and administration.

Resolution order, first match wins:

1. inactive account ............ refused
2. explicit user denial ........ refused (even for the "admin" role)
3. object rule (deny/grant) .... applies to that record only
4. explicit user grant ......... allowed
5. any active role ............. allowed
6. otherwise ................... refused

Superusers pass every check; their use of sensitive permissions is audited.
"""
from dataclasses import dataclass, field
from itertools import count

from django.contrib.contenttypes.models import ContentType
from django.contrib.sessions.models import Session
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.db.models import Q
from django.utils import timezone
from django.utils.text import slugify

from apps.notifications.models import PushDevice

from . import audit
from .models import (
    AccessLog, Effect, ObjectPermission, Permission, PermissionChange, Role, RolePermission, TwoFactorDevice,
    UserPermissionOverride, UserRole, UserSession,
)

_generation = count(1)
_current_generation = 0


def invalidate():
    """Drop every cached resolution in this process (called by signals)."""
    global _current_generation
    _current_generation = next(_generation)


@dataclass
class Effective:
    granted: set = field(default_factory=set)
    denied: set = field(default_factory=set)
    sources: dict = field(default_factory=dict)
    next_expiry: object = None


def active_roles(user):
    now = timezone.now()
    return Role.objects.filter(is_active=True).filter(
        Q(slug=user.role) | Q(pk__in=UserRole.objects.active(now).filter(user=user).values('role_id'))
    ).distinct()


def effective(user):
    """Cached per user instance; refreshed on any rule change or expiry."""
    now = timezone.now()
    key = (_current_generation, user.pk, user.role, user.is_active)
    cached = getattr(user, '_effective_permissions', None)
    if cached and cached[0] == key and (cached[1].next_expiry is None or cached[1].next_expiry > now):
        return cached[1]
    result = Effective()
    if user.is_active and user.pk:
        for codename, role in RolePermission.objects.filter(role__in=active_roles(user)).values_list(
                'permission__codename', 'role__name'):
            result.granted.add(codename)
            result.sources.setdefault(codename, []).append(f'Rôle : {role}')
        expiries = list(UserRole.objects.active(now).filter(
            user=user, expires_at__isnull=False).values_list('expires_at', flat=True))
        for row in UserPermissionOverride.objects.active(now).filter(user=user).select_related('permission'):
            code = row.permission.codename
            if row.expires_at:
                expiries.append(row.expires_at)
            if row.effect == Effect.DENY:
                result.denied.add(code)
                result.sources[code] = ['Refus individuel']
            else:
                result.granted.add(code)
                result.sources.setdefault(code, []).append('Autorisation individuelle')
        result.granted -= result.denied
        result.next_expiry = min(expiries, default=None)
    user._effective_permissions = (key, result)
    return result


def _object_effect(user, codename, obj):
    rules = ObjectPermission.objects.active().filter(
        user=user, permission__codename=codename, object_id=obj.pk,
        content_type=ContentType.objects.get_for_model(obj),
    ).values_list('effect', flat=True)
    effects = set(rules)
    if Effect.DENY in effects:
        return Effect.DENY
    return Effect.GRANT if effects else None


def can(user, codename, obj=None):
    if user is None or not user.is_authenticated or not user.is_active:
        return False
    if user.is_superuser:
        return True
    resolved = effective(user)
    if codename in resolved.denied:
        return False
    if obj is not None and obj.pk:
        effect = _object_effect(user, codename, obj)
        if effect:
            return effect == Effect.GRANT
    return codename in resolved.granted


def object_rule_ids(user, codename, model):
    """(granted ids, denied ids) used to widen or narrow list querysets."""
    rows = ObjectPermission.objects.active().filter(
        user=user, permission__codename=codename, content_type=ContentType.objects.get_for_model(model),
    ).values_list('object_id', 'effect')
    granted, denied = set(), set()
    for object_id, effect in rows:
        (granted if effect == Effect.GRANT else denied).add(object_id)
    return granted - denied, denied


def authorize(user, codename, obj=None):
    """Raise PermissionDenied unless allowed. Call this from views, services and the API."""
    if not can(user, codename, obj):
        # Logged by ActorMiddleware: a row written here would vanish with the caller's rollback.
        raise PermissionDenied(f'Permission requise : {codename}')
    if user.is_superuser and Permission.objects.filter(codename=codename, is_sensitive=True).exists():
        audit.record('superuser.sensitive', obj, user=user, module=codename.split('.')[0],
                     changes={'permission': codename})


def role_codes(user):
    """Everything a person's roles grant, whether or not the account is active."""
    return set(RolePermission.objects.filter(role__in=active_roles(user)).values_list('permission__codename', flat=True))


def can_administer(actor, target):
    """Changing an account (address, role, status) can take it over, so nobody
    may do it to someone holding more than they do."""
    if actor.is_superuser or actor.pk == target.pk:
        return True
    return not target.is_superuser and role_codes(target) <= effective(actor).granted


def require_administer(actor, target):
    if not can_administer(actor, target):
        raise PermissionDenied('Ce compte dispose de droits que vous ne possédez pas.')


def can_give_primary_role(actor, slug):
    codes = RolePermission.objects.filter(role__slug=slug).values_list('permission__codename', flat=True)
    return actor.is_superuser or set(codes) <= effective(actor).granted


# ---------------------------------------------------------------- administration

def _guard_escalation(actor, codenames):
    """Nobody may hand out a permission they do not hold themselves."""
    if actor is None or actor.is_superuser:
        return
    missing = sorted(code for code in codenames if not can(actor, code))
    if missing:
        raise PermissionDenied('Vous ne pouvez pas accorder des permissions que vous ne possédez pas : '
                               + ', '.join(missing[:5]))


def _log_change(actor, summary, *, user=None, role=None, **details):
    invalidate()
    PermissionChange.objects.create(actor=actor, user=user, role=role, summary=summary[:300],
                                    details=audit.clean_changes(details))
    audit.record('permission.change', role or user, user=actor, module='access',
                 changes={'summary': summary, **details})


@transaction.atomic
def set_role_permissions(role, codenames, actor):
    authorize(actor, 'access.manage_role')
    wanted = set(Permission.objects.filter(codename__in=codenames).values_list('codename', flat=True))
    current = set(role.permissions.values_list('codename', flat=True))
    added, removed = wanted - current, current - wanted
    if not added and not removed:
        return added, removed
    _guard_escalation(actor, added)
    if role.slug == 'admin' and removed and not actor.is_superuser:
        raise ValidationError("Seul un superutilisateur peut réduire le rôle Administrateur.")
    RolePermission.objects.filter(role=role, permission__codename__in=removed).delete()
    RolePermission.objects.bulk_create([
        RolePermission(role=role, permission=permission, granted_by=actor)
        for permission in Permission.objects.filter(codename__in=added)
    ])
    _log_change(actor, f'Rôle « {role} » : +{len(added)} / −{len(removed)} permission(s)', role=role,
                added=sorted(added), removed=sorted(removed))
    return added, removed


@transaction.atomic
def save_role(role, actor):
    """Create or rename a role. Its permissions go through set_role_permissions."""
    authorize(actor, 'access.manage_role')
    creating = role.pk is None
    if creating:
        base = slugify(role.name)[:90] or 'role'
        role.slug, n = base, 2
        while Role.objects.filter(slug=role.slug).exists():
            role.slug, n = f'{base}-{n}', n + 1
    elif role.slug == 'admin' and not role.is_active:
        raise ValidationError('Le rôle Administrateur ne peut pas être désactivé.')
    role.save()
    _log_change(actor, f'Rôle « {role} » {"créé" if creating else "modifié"}', role=role, active=role.is_active)
    return role


@transaction.atomic
def duplicate_role(role, actor):
    copy = save_role(Role(name=_free_name(role.name), description=role.description), actor)
    set_role_permissions(copy, role.permissions.values_list('codename', flat=True), actor)
    return copy


def _free_name(name):
    candidate, n = f'{name[:85]} (copie)', 2
    while Role.objects.filter(name=candidate).exists():
        candidate, n = f'{name[:85]} (copie {n})', n + 1
    return candidate


@transaction.atomic
def delete_role(role, actor):
    authorize(actor, 'access.manage_role')
    if role.is_system:
        raise ValidationError('Un rôle système ne peut pas être supprimé. Désactivez-le.')
    if role.user_roles.exists():
        raise ValidationError('Retirez d’abord ce rôle aux personnes qui le portent.')
    _log_change(actor, f'Rôle « {role} » supprimé', permissions=sorted(role.permissions.values_list('codename', flat=True)))
    role.delete()


@transaction.atomic
def assign_role(user, role, actor, expires_at=None):
    authorize(actor, 'access.assign_role')
    _guard_escalation(actor, role.permissions.values_list('codename', flat=True))
    if expires_at and expires_at <= timezone.now():
        raise ValidationError("La date d'expiration doit être dans le futur.")
    assignment, _ = UserRole.objects.update_or_create(
        user=user, role=role, defaults={'expires_at': expires_at, 'assigned_by': actor})
    _log_change(actor, f'Rôle « {role} » attribué à {user}', user=user, role=role, expires_at=expires_at)
    return assignment


@transaction.atomic
def revoke_role(user, role, actor):
    authorize(actor, 'access.assign_role')
    deleted, _ = UserRole.objects.filter(user=user, role=role).delete()
    if deleted:
        _log_change(actor, f'Rôle « {role} » retiré à {user}', user=user, role=role)


@transaction.atomic
def set_override(user, permission, effect, actor, *, expires_at=None, reason=''):
    authorize(actor, 'access.manage_permission')
    if effect not in Effect.values:
        raise ValidationError('Effet invalide.')
    _own_rights(user, actor)
    if effect == Effect.GRANT:
        _guard_escalation(actor, [permission.codename])
    if expires_at and expires_at <= timezone.now():
        raise ValidationError("La date d'expiration doit être dans le futur.")
    override, _ = UserPermissionOverride.objects.update_or_create(
        user=user, permission=permission,
        defaults={'effect': effect, 'expires_at': expires_at, 'reason': reason, 'created_by': actor})
    _log_change(actor, f'{Effect(effect).label} {permission.codename} — {user}', user=user,
                permission=permission.codename, effect=effect, expires_at=expires_at, reason=reason)
    return override


@transaction.atomic
def clear_override(override, actor):
    authorize(actor, 'access.manage_permission')
    _own_rights(override.user, actor)
    user, code, effect = override.user, override.permission.codename, override.effect
    override.delete()
    _log_change(actor, f'Exception {code} supprimée — {user}', user=user, permission=code, effect=effect)


@transaction.atomic
def set_object_rule(user, permission, obj, effect, actor, expires_at=None):
    authorize(actor, 'access.manage_permission')
    _own_rights(user, actor)
    if effect not in Effect.values:
        raise ValidationError('Effet invalide.')
    if expires_at and expires_at <= timezone.now():
        raise ValidationError("La date d'expiration doit être dans le futur.")
    if effect == Effect.GRANT:
        _guard_escalation(actor, [permission.codename])
    rule, _ = ObjectPermission.objects.update_or_create(
        user=user, permission=permission, content_type=ContentType.objects.get_for_model(obj), object_id=obj.pk,
        defaults={'effect': effect, 'expires_at': expires_at, 'created_by': actor})
    _log_change(actor, f'{Effect(effect).label} {permission.codename} sur « {obj} » — {user}', user=user,
                permission=permission.codename, target=str(obj), effect=effect)
    return rule


@transaction.atomic
def clear_object_rule(rule, actor):
    authorize(actor, 'access.manage_permission')
    _own_rights(rule.user, actor)
    _log_change(actor, f'Règle {rule.permission.codename} sur « {rule.target} » supprimée — {rule.user}', user=rule.user,
                permission=rule.permission.codename, effect=rule.effect)
    rule.delete()


def _own_rights(user, actor):
    if user.pk == actor.pk and not actor.is_superuser:
        raise PermissionDenied('Vous ne pouvez pas modifier vos propres permissions.')


# ---------------------------------------------------------------- accounts & sessions

def _push_device(session_key):
    """The device registered from this session, or None."""
    session = Session.objects.filter(session_key=session_key or '').first()
    return session.get_decoded().get('push_device') if session else None


def end_sessions(user, *, except_key=None):
    sessions = UserSession.objects.filter(user=user, ended_at__isnull=True).exclude(session_key=except_key or '')
    keys = list(sessions.values_list('session_key', flat=True))
    # Every device goes, even one whose session ended by itself: it would still show alerts.
    PushDevice.objects.filter(user=user).exclude(pk=_push_device(except_key)).delete()
    Session.objects.filter(session_key__in=keys).delete()
    sessions.update(ended_at=timezone.now())
    return len(keys)


@transaction.atomic
def revoke_session(session, actor):
    if session.user_id != actor.pk:
        authorize(actor, 'access.manage_session')
    PushDevice.objects.filter(user=session.user_id, pk=_push_device(session.session_key)).delete()
    Session.objects.filter(session_key=session.session_key).delete()
    session.ended_at = timezone.now()
    session.save(update_fields=['ended_at'])
    audit.log_access(AccessLog.Event.SESSION_REVOKED, session.user, f'par {actor.get_username()}')


@transaction.atomic
def set_account_active(user, active, actor, reason=''):
    authorize(actor, 'access.manage_users')
    if user.pk == actor.pk:
        raise ValidationError('Vous ne pouvez pas suspendre votre propre compte.')
    require_administer(actor, user)
    if not active and user.role == 'admin' and not type(user).objects.filter(
            role='admin', is_active=True).exclude(pk=user.pk).exists():
        raise ValidationError('Le dernier administrateur actif ne peut pas être suspendu.')
    user.is_active = active
    user.save(update_fields=['is_active'])
    if not active:
        end_sessions(user)
    event = AccessLog.Event.ACTIVATED if active else AccessLog.Event.SUSPENDED
    audit.log_access(event, user, reason or f'par {actor.get_username()}')
    audit.record('account.activate' if active else 'account.suspend', user, user=actor, module='access',
                 changes={'reason': reason})


@transaction.atomic
def reset_two_factor(user, actor):
    """For someone who lost their phone and their recovery codes."""
    authorize(actor, 'access.manage_users')
    require_administer(actor, user)
    deleted, _ = TwoFactorDevice.objects.filter(user=user).delete()
    if not deleted:
        raise ValidationError("La double authentification n'est pas activée.")
    end_sessions(user)
    audit.log_access(AccessLog.Event.TWO_FACTOR, user, f'réinitialisée par {actor.get_username()}')
    audit.record('account.two_factor_reset', user, user=actor, module='access')
