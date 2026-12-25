from django.contrib.contenttypes.models import ContentType
from django.db.models import Model

from .context import current_actor
from .models import AccessLog, AuditLog

REDACTED = '[masqué]'
SECRET_MARKERS = ('password', 'secret', 'token', 'hash', 'encrypted', 'api_key')


def _plain(value):
    if value is None or isinstance(value, (bool, int, str)):
        return value
    if isinstance(value, Model):
        return str(value)
    return str(value)


def clean_changes(changes):
    """JSON-safe copy with anything secret-looking masked."""
    result = {}
    for key, value in (changes or {}).items():
        if any(marker in key.lower() for marker in SECRET_MARKERS):
            result[key] = REDACTED
        elif isinstance(value, (list, tuple)):
            result[key] = [_plain(item) for item in value]
        else:
            result[key] = _plain(value)
    return result


def record(action, obj=None, *, user=None, module='', changes=None):
    actor = current_actor()
    user = user or actor.user
    if user is not None and not getattr(user, 'pk', None):
        user = None
    return AuditLog.objects.create(
        actor=user,
        actor_label=(user.get_full_name() or user.get_username())[:200] if user else 'système',
        action=action[:80],
        module=module or (obj._meta.app_label if obj is not None else ''),
        content_type=ContentType.objects.get_for_model(obj) if obj is not None else None,
        object_id=str(obj.pk or '') if obj is not None else '',
        object_repr=str(obj)[:255] if obj is not None else '',
        changes=clean_changes(changes),
        ip_address=actor.ip,
    )


def log_access(event, user=None, detail=''):
    actor = current_actor()
    return AccessLog.objects.create(
        user=user if user is not None and getattr(user, 'pk', None) else None,
        event=event, detail=detail[:255], ip_address=actor.ip, user_agent=actor.user_agent[:300],
    )


def field_changes(form):
    """{field: [before, after]} for a bound ModelForm."""
    changes = {}
    for name in form.changed_data:
        value = form.cleaned_data.get(name)
        if hasattr(value, 'all') and not isinstance(value, Model):
            value = ', '.join(str(item) for item in value)
        changes[name] = [_plain(form.initial.get(name)), _plain(value)]
    return changes
