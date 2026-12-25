from apps.erp.resource import Resource, register, register_module

from .models import AccessLog, AuditLog, PermissionChange

register_module('access', 'Accès et sécurité', 'fa-shield-halved', 90, links=[
    ('Comptes et droits', 'access:users', 'fa-user-shield', 'access.view_role'),
    ('Rôles', 'access:roles', 'fa-user-tag', 'access.view_role'),
    ('Matrice des permissions', 'access:matrix', 'fa-table-cells', 'access.view_role'),
])


class History(Resource):
    """Append-only: readable and exportable, never editable."""
    module = 'access'
    sensitive_module = True
    can_create = can_update = can_delete = False
    date_field = 'created_at'


@register
class AuditResource(History):
    model, slug, noun, icon = AuditLog, 'audit', 'audit', 'fa-clipboard-list'
    list_display = ('created_at', 'actor_label', 'action', 'module', 'object_repr', 'ip_address')
    search_fields = ('actor_label', 'action', 'object_repr')
    select_related = ('actor',)
    detail_fields = list_display + (('Détails', lambda a: _lines(a.changes)),)


@register
class AccessLogResource(History):
    model, slug, noun, icon = AccessLog, 'logs', 'audit', 'fa-door-open'
    title, title_plural = 'Accès', 'Journal des accès'
    list_display = ('created_at', 'user', 'event', 'detail', 'ip_address')
    list_filter = ('event',)
    search_fields = ('user__username', 'user__first_name', 'user__last_name', 'detail')
    select_related = ('user',)
    detail_fields = list_display + ('user_agent',)


@register
class ChangeResource(History):
    model, slug, noun, icon = PermissionChange, 'changes', 'audit', 'fa-clock-rotate-left'
    title, title_plural = 'Changement de droits', 'Changements de droits'
    list_display = ('created_at', 'actor', 'summary', 'user', 'role')
    list_filter = ('role',)
    search_fields = ('summary', 'user__username', 'actor__username')
    select_related = ('actor', 'user', 'role')
    detail_fields = list_display + (('Détails', lambda c: _lines(c.details)),)


def _lines(data):
    def show(value):
        return ', '.join(map(str, value)) if isinstance(value, list) else str(value)
    return ' · '.join(f'{key} : {show(value)}' for key, value in (data or {}).items()) or '—'
