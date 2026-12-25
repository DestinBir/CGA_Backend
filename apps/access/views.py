from django.conf import settings
from django.contrib import messages
from django.contrib.auth import get_user_model
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied, ValidationError
from django.core.paginator import Paginator
from django.db.models import Count, Exists, OuterRef, Q
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.utils.html import format_html_join
from django.utils.safestring import mark_safe
from django.views.decorators.http import require_POST

from apps.erp.resource import modules

from . import audit, forms, services, totp
from .models import (
    AccessLog, Action, ObjectPermission, Permission, PermissionChange, Role, RolePermission, TwoFactorDevice,
    UserPermissionOverride, UserRole, UserSession,
)

User = get_user_model()


def _page(request, template, title, **context):
    return render(request, f'erp/access/{template}.html', {
        'page_title': title, 'module_info': modules['access'], **context})


def _attempt(request, function, *args, done=None, **kwargs):
    """Run a service; explain a refusal instead of failing."""
    try:
        result = function(*args, **kwargs)
    except (PermissionDenied, ValidationError) as exc:
        for message in getattr(exc, 'messages', None) or [str(exc)]:
            messages.error(request, message)
        return None
    if done:
        messages.success(request, done)
    return result if result is not None else True


def _form_errors(request, form):
    for name, errors in form.errors.items():
        label = form.fields[name].label if name in form.fields else ''
        messages.error(request, f'{label} : {errors[0]}' if label else errors[0])


def _module_label(slug):
    return modules[slug].label if slug in modules else {
        'content': 'Contenu du site', 'finance': 'Facturation', 'settings': 'Paramètres', 'dashboard': 'Tableau de bord',
        'services': 'Services', 'startups': 'Startups', 'reporting': 'Rapports'}.get(slug, slug.capitalize())


# ---------------------------------------------------------------- accounts

@login_required
def users(request):
    services.authorize(request.user, 'access.view_role')
    rows = User.objects.annotate(
        extra_roles=Count('user_roles', distinct=True), exceptions=Count('permission_overrides', distinct=True),
        has_two_factor=Exists(TwoFactorDevice.objects.filter(user=OuterRef('pk'), confirmed_at__isnull=False)),
    ).order_by('-is_active', 'first_name', 'last_name', 'username')
    query, role, status = (request.GET.get(k, '').strip() for k in ('q', 'role', 'status'))
    for word in query.split()[:5]:
        rows = rows.filter(Q(username__icontains=word) | Q(first_name__icontains=word) | Q(last_name__icontains=word)
                           | Q(email__icontains=word))
    if role:
        rows = rows.filter(Q(role=role) | Q(user_roles__role__slug=role)).distinct()
    if status in ('active', 'suspended'):
        rows = rows.filter(is_active=status == 'active')
    page = Paginator(rows, 25).get_page(request.GET.get('page'))
    return _page(request, 'users', 'Comptes et droits', page_obj=page, is_paginated=page.has_other_pages(), q=query, role=role,
                 status=status, roles=Role.objects.all(), pagination_query=_query(request))


def _query(request):
    params = request.GET.copy()
    params.pop('page', None)
    return params.urlencode()


@login_required
def user_detail(request, pk):
    services.authorize(request.user, 'access.view_role')
    person = get_object_or_404(User, pk=pk)
    actor = request.user
    now = timezone.now()
    resolved = services.effective(person)
    grouped = {}
    for p in Permission.objects.all():
        state = ('denied' if p.codename in resolved.denied else
                 'granted' if person.is_active and (person.is_superuser or p.codename in resolved.granted) else 'none')
        sources = resolved.sources.get(p.codename, [])
        if person.is_superuser and state == 'granted':
            sources = ['Superutilisateur']
        group = grouped.setdefault(p.module, {'label': _module_label(p.module), 'rows': [], 'granted': 0})
        group['rows'].append({'permission': p, 'state': state, 'sources': sources})
        group['granted'] += state == 'granted'
    rules = [{'rule': r, 'expired': bool(r.expires_at and r.expires_at <= now)}
             for r in ObjectPermission.objects.filter(user=person).select_related('permission', 'content_type', 'created_by')]
    may = {name: services.can(actor, f'access.{code}') for name, code in {
        'roles': 'assign_role', 'permissions': 'manage_permission', 'account': 'manage_users',
        'sessions': 'manage_session', 'audit': 'view_audit'}.items()}
    own = actor.pk == person.pk
    may['permissions'] = may['permissions'] and (actor.is_superuser or not own)
    may['account'] = may['account'] and not own and services.can_administer(actor, person)
    return _page(
        request, 'user', str(person), person=person, may=may, own=own, now=now,
        roles=UserRole.objects.filter(user=person).select_related('role', 'assigned_by'),
        overrides=UserPermissionOverride.objects.filter(user=person).select_related('permission', 'created_by'),
        rules=rules, groups=sorted(grouped.values(), key=lambda g: g['label']),
        granted_total=sum(g['granted'] for g in grouped.values()),
        sessions=UserSession.objects.filter(user=person, ended_at=None)[:20] if own or may['sessions'] else (),
        changes=PermissionChange.objects.filter(user=person).select_related('actor')[:15],
        logs=AccessLog.objects.filter(user=person)[:15] if own or may['audit'] else (),
        two_factor=totp.is_enabled(person),
        role_form=forms.AssignRoleForm(), override_form=forms.OverrideForm(prefix='o'), rule_form=forms.ObjectRuleForm(prefix='r'))


@login_required
@require_POST
def user_action(request, pk, name):
    person = get_object_or_404(User, pk=pk)
    actor, post = request.user, request.POST

    def owned(model, field='id'):
        return get_object_or_404(model, pk=post.get(field) or 0, user=person)

    if name == 'role-add':
        form = forms.AssignRoleForm(post)
        if form.is_valid():
            role = form.cleaned_data['role']
            _attempt(request, services.assign_role, person, role, actor, form.cleaned_data['expires_at'], done=f'Rôle « {role} » attribué.')
        else:
            _form_errors(request, form)
    elif name == 'role-remove':
        role = owned(UserRole).role
        _attempt(request, services.revoke_role, person, role, actor, done=f'Rôle « {role} » retiré.')
    elif name == 'override-add':
        form = forms.OverrideForm(post, prefix='o')
        if form.is_valid():
            data = form.cleaned_data
            _attempt(request, services.set_override, person, data['permission'], data['effect'], actor,
                     expires_at=data['expires_at'], reason=data['reason'], done='Exception enregistrée.')
        else:
            _form_errors(request, form)
    elif name == 'override-remove':
        _attempt(request, services.clear_override, owned(UserPermissionOverride), actor, done='Exception supprimée.')
    elif name == 'rule-add':
        form = forms.ObjectRuleForm(post, prefix='r')
        if form.is_valid():
            data = form.cleaned_data
            resource = forms.resource_codes()[data['permission'].codename]
            record = get_object_or_404(resource.visible(actor), pk=data['record'])
            _attempt(request, services.set_object_rule, person, data['permission'], record, data['effect'], actor,
                     data['expires_at'], done='Règle enregistrée.')
        else:
            _form_errors(request, form)
    elif name == 'rule-remove':
        _attempt(request, services.clear_object_rule, owned(ObjectPermission), actor, done='Règle supprimée.')
    elif name == 'session-end':
        _attempt(request, services.revoke_session, owned(UserSession), actor, done='Session fermée.')
    elif name == 'sessions-end':
        if person.pk != actor.pk:
            services.authorize(actor, 'access.manage_session')
        count = services.end_sessions(person, except_key=request.session.session_key if person.pk == actor.pk else None)
        messages.success(request, f'{count} session(s) fermée(s).')
    elif name in ('suspend', 'activate'):
        _attempt(request, services.set_account_active, person, name == 'activate', actor, post.get('reason', '')[:200],
                 done='Compte réactivé.' if name == 'activate' else 'Compte suspendu et sessions fermées.')
    elif name == 'reset-two-factor':
        _attempt(request, services.reset_two_factor, person, actor, done='Double authentification réinitialisée.')
    elif name == 'reset-password':
        services.authorize(actor, 'access.manage_users')
        if _attempt(request, services.require_administer, actor, person):
            from apps.accounts.services import send_reset
            if not person.email or not person.is_active:
                messages.error(request, 'Ce compte est suspendu ou n’a pas d’adresse e-mail.')
            else:
                send_reset(person, request)
                audit.record('account.password_reset_sent', person, user=actor, module='access')
                messages.success(request, 'Lien de réinitialisation envoyé.')
    else:
        return HttpResponse(status=404)
    if person.pk == actor.pk and post.get('from') == 'me':
        return redirect('access:me')
    return redirect('access:user', pk=pk)


@login_required
def rule_records(request, pk):
    """Options of the record list, filled when a permission is chosen."""
    services.authorize(request.user, 'access.manage_permission')
    resource = forms.resource_codes().get(request.GET.get('r-permission', ''))
    rows = resource.visible(request.user)[:300] if resource else []
    return HttpResponse(mark_safe('<option value="">— Choisir —</option>') + format_html_join(
        '', '<option value="{}">{}</option>', ((o.pk, str(o)) for o in rows)))


# ---------------------------------------------------------------- roles

@login_required
def roles(request):
    services.authorize(request.user, 'access.view_role')
    rows = list(Role.objects.annotate(grants=Count('role_permissions', distinct=True)))
    primary = dict(User.objects.values_list('role').annotate(n=Count('pk')))
    extra = dict(UserRole.objects.active().values_list('role').annotate(n=Count('pk')))
    for role in rows:
        role.people = primary.get(role.slug, 0) + extra.get(role.pk, 0)
    return _page(request, 'roles', 'Rôles', roles=rows, can_manage=services.can(request.user, 'access.manage_role'))


@login_required
def role_edit(request, pk=None):
    services.authorize(request.user, 'access.manage_role')
    role = get_object_or_404(Role, pk=pk) if pk else None
    form = forms.RoleForm(request.POST or None, instance=role)
    if request.method == 'POST' and form.is_valid():
        saved = _attempt(request, services.save_role, form.save(commit=False), request.user, done='Rôle enregistré.')
        if saved:
            return redirect('access:role', pk=saved.pk)
    return _page(request, 'role_form', 'Modifier le rôle' if role else 'Nouveau rôle', form=form, role=role)


VERBS = list(Action.choices)


def permission_grid(selected, holder=None):
    """Modules, each with one row per kind of record and one column per verb."""
    grid = {}
    for p in Permission.objects.all():
        module = grid.setdefault(p.module, {'slug': p.module, 'label': _module_label(p.module), 'verbs': [], 'rows': {}, 'count': 0, 'total': 0})
        verb, _, noun = p.codename.split('.')[1].partition('_')
        standard = verb == p.action
        row = module['rows'].setdefault(noun if standard else p.codename, {
            'label': p.name.split(' : ', 1)[-1].capitalize(), 'cells': {}})
        checked = p.codename in selected
        row['cells'][p.action] = {'permission': p, 'checked': checked,
                                  'locked': not checked and holder is not None and not services.can(holder, p.codename)}
        module['count'] += checked
        module['total'] += 1
    for module in grid.values():
        used = {verb for row in module['rows'].values() for verb in row['cells']}
        module['verbs'] = [(v, label) for v, label in VERBS if v in used]
        module['rows'] = [{'label': row['label'], 'cells': [row['cells'].get(v) for v, _ in module['verbs']]}
                          for row in module['rows'].values()]
    return sorted(grid.values(), key=lambda m: m['label'])


@login_required
def role_detail(request, pk):
    services.authorize(request.user, 'access.view_role')
    role = get_object_or_404(Role, pk=pk)
    can_manage = services.can(request.user, 'access.manage_role')
    if request.method == 'POST':
        if _attempt(request, services.set_role_permissions, role, request.POST.getlist('permission'), request.user):
            messages.success(request, 'Permissions du rôle enregistrées. Elles s’appliquent immédiatement.')
        return redirect('access:role', pk=pk)
    people = User.objects.filter(Q(role=role.slug) | Q(pk__in=UserRole.objects.active().filter(role=role).values('user')))
    return _page(
        request, 'role', role.name, role=role, can_manage=can_manage, people=people[:50], people_count=people.count(),
        grid=permission_grid(set(role.permissions.values_list('codename', flat=True)), request.user if can_manage else None),
        changes=PermissionChange.objects.filter(role=role).select_related('actor')[:10])


@login_required
@require_POST
def role_action(request, pk, name):
    role = get_object_or_404(Role, pk=pk)
    if name == 'duplicate':
        copy = _attempt(request, services.duplicate_role, role, request.user, done='Rôle copié. Renommez-le puis ajustez ses permissions.')
        return redirect('access:role_edit', pk=copy.pk) if copy else redirect('access:role', pk=pk)
    if name == 'delete' and _attempt(request, services.delete_role, role, request.user, done='Rôle supprimé.'):
        return redirect('access:roles')
    return redirect('access:role', pk=pk)


@login_required
def matrix(request):
    services.authorize(request.user, 'access.view_role')
    slugs = sorted(set(Permission.objects.values_list('module', flat=True)), key=_module_label)
    module = request.GET.get('module') if request.GET.get('module') in slugs else (slugs[0] if slugs else '')
    columns = list(Role.objects.filter(is_active=True))
    held = set(RolePermission.objects.filter(permission__module=module).values_list('role_id', 'permission_id'))
    rows = [{'permission': p, 'cells': [(role, (role.pk, p.pk) in held) for role in columns]}
            for p in Permission.objects.filter(module=module)]
    return _page(request, 'matrix', 'Matrice des permissions', columns=columns, rows=rows, module=module,
                 choices=[(s, _module_label(s)) for s in slugs])


# ---------------------------------------------------------------- my security

@login_required
def me(request):
    user = request.user
    enabled = totp.is_enabled(user)
    secret = None if enabled else totp.pending_secret(user)
    return _page(
        request, 'me', 'Ma sécurité', enabled=enabled, secret=secret,
        qr=mark_safe(totp.qr_svg(totp.provisioning_uri(user, secret))) if secret else '',
        required=user.role in settings.TWO_FACTOR_REQUIRED_ROLES, form=forms.CodeForm(),
        recovery_left=len(user.two_factor.recovery_hashes) if enabled else 0,
        sessions=UserSession.objects.filter(user=user, ended_at=None)[:20], current=request.session.session_key,
        logs=AccessLog.objects.filter(user=user)[:12])


def _codes_page(request, user):
    response = _page(request, 'recovery', 'Codes de secours', codes=totp.new_recovery_codes(user))
    response['Cache-Control'] = 'no-store'
    return response


@login_required
@require_POST
def two_factor(request, name):
    user = request.user
    if name == 'start':
        if totp.is_enabled(user):
            messages.info(request, 'La double authentification est déjà active.')
        else:
            totp.begin_setup(user)
        return redirect('access:me')
    if not totp.attempt_allowed(user):
        messages.error(request, 'Trop de codes erronés. Réessayez dans quelques minutes.')
        return redirect('access:me')
    if name == 'recovery' and not totp.is_enabled(user):
        return redirect('access:me')
    code = request.POST.get('code', '')
    if not (totp.verify(user, code) or (name != 'confirm' and totp.use_recovery_code(user, code))):
        messages.error(request, 'Code incorrect. Vérifiez l’heure de votre téléphone puis réessayez.')
        return redirect('access:me')
    totp.clear_attempts(user)
    if name == 'disable':
        if user.role in settings.TWO_FACTOR_REQUIRED_ROLES:
            messages.error(request, 'Votre rôle exige la double authentification.')
            return redirect('access:me')
        TwoFactorDevice.objects.filter(user=user).delete()
        audit.log_access(AccessLog.Event.TWO_FACTOR, user, 'désactivée')
        messages.success(request, 'Double authentification désactivée.')
        return redirect('access:me')
    if name == 'confirm':
        audit.log_access(AccessLog.Event.TWO_FACTOR, user, 'activée')
        services.end_sessions(user, except_key=request.session.session_key)
    return _codes_page(request, user)
