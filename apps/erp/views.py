import calendar as pycalendar
import datetime
import json

from django import forms
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied, ValidationError
from django.core.paginator import Paginator
from django.db import IntegrityError, models
from django.db.models import ProtectedError, Q, Sum
from django.http import FileResponse, Http404, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.utils.dateparse import parse_date
from django.utils.http import content_disposition_header
from django.views.decorators.http import require_http_methods, require_POST

from apps.access.services import can

from . import agenda
from .exporting import FORMATS, export_response
from .resource import (
    TONES, Cell, cell, export_value, get_resource, has_field, modules, registry, style_field,
)

PAGE_SIZE = 25
EXPORT_LIMIT = 10_000


def _resource(request, module, slug, verb='view'):
    resource = get_resource(module, slug)
    if resource is None:
        raise Http404
    if verb == 'view' and not resource.is_reachable(request.user):
        resource.authorize(request.user, 'view')
    elif verb != 'view':
        resource.authorize(request.user, verb)
    return resource


def _object(request, resource, pk):
    """404 (not 403) outside the user's scope, so ids cannot be probed."""
    return get_object_or_404(resource.visible(request.user), pk=pk)


def _errors(request, exc):
    for message in getattr(exc, 'messages', None) or [str(exc)]:
        messages.error(request, message)


def menu_for(user):
    """Modules and entries the user can open, in display order."""
    result = []
    for info in sorted(modules.values(), key=lambda m: (m.order, m.label)):
        entries = [{'label': r.label_plural, 'url': r.url(), 'icon': r.icon, 'description': r.description}
                   for r in registry.values() if r.module == info.slug and r.in_menu and r.is_reachable(user)]
        links = [{'label': label, 'url': reverse(name), 'icon': icon, 'description': ''}
                 for label, name, icon, code in info.links if code is None or can(user, code)]
        if entries or links:
            result.append({'info': info, 'entries': links + entries})
    return result


@login_required
def hub(request):
    return render(request, 'erp/hub.html', {'page_title': 'Tous les modules', 'menu': menu_for(request.user)})


@login_required
def agenda_view(request):
    today = timezone.localdate()
    spans = [(7, '7 jours'), (30, '30 jours'), (90, '3 mois')]
    days = int(request.GET['days']) if request.GET.get('days') in {str(v) for v, _ in spans} else 30
    return render(request, 'erp/agenda.html', {
        'page_title': 'Échéances et approbations', 'spans': spans, 'days': days, 'today': today,
        'approvals': agenda.approvals(request.user),
        'items': agenda.deadlines(today - datetime.timedelta(days=30), today + datetime.timedelta(days=days), request.user, limit=300)})


# ---------------------------------------------------------------- list

def _filters(resource, params):
    """[(name, label, choices, selected)] for the filter bar."""
    result = []
    for name in resource.list_filter:
        model_field = resource.model._meta.get_field(name)
        label = str(model_field.verbose_name)
        if model_field.choices:
            choices = [(str(v), str(l)) for v, l in model_field.choices]
        elif isinstance(model_field, models.BooleanField):
            choices = [('1', 'Oui'), ('0', 'Non')]
        else:
            used = resource.model._default_manager.order_by().values(name).distinct()
            choices = [(str(o.pk), str(o)) for o in model_field.related_model._default_manager.filter(pk__in=used)[:200]]
        result.append({'name': name, 'label': label[:1].upper() + label[1:], 'choices': choices,
                       'selected': params.get(name, '')})
    return result


def _apply(resource, queryset, params):
    query = params.get('q', '').strip()
    if query and resource.search_fields:
        for word in query.split()[:6]:
            condition = Q()
            for lookup in resource.search_fields:
                condition |= Q(**{f'{lookup}__icontains': word})
            queryset = queryset.filter(condition)
        queryset = queryset.distinct()
    for name in resource.list_filter:
        value = params.get(name, '')
        if not value:
            continue
        model_field = resource.model._meta.get_field(name)
        if isinstance(model_field, models.BooleanField):
            queryset = queryset.filter(**{name: value == '1'})
        elif model_field.is_relation:
            queryset = queryset.filter(**{name: int(value)}) if value.isdigit() else queryset.none()
        else:
            queryset = queryset.filter(**{name: value})
    if resource.date_field:
        is_datetime = isinstance(resource.model._meta.get_field(resource.date_field), models.DateTimeField)
        for param, lookup in (('from', 'gte'), ('to', 'lte')):
            try:
                value = parse_date(params.get(param, ''))
            except ValueError:
                value = None
            if value:
                suffix = f'date__{lookup}' if is_datetime else lookup
                queryset = queryset.filter(**{f'{resource.date_field}__{suffix}': value})
    sort = params.get('sort', '')
    if sort and has_field(resource.model, sort.lstrip('-')) and sort.lstrip('-') in resource.list_display:
        queryset = queryset.order_by(sort, 'pk')
    elif not queryset.ordered:
        queryset = queryset.order_by('-pk')
    return queryset


def _columns(resource, user):
    hidden = resource.hidden_fields(user)
    return [spec for spec in resource.list_display
            if not (isinstance(spec, str) and spec in hidden)
            and not (isinstance(spec, (tuple, list)) and isinstance(spec[1], str) and spec[1].split('__')[0] in hidden)]


def _headers(resource, columns, params):
    headers = []
    for spec in columns:
        if isinstance(spec, str) and has_field(resource.model, spec):
            label = str(resource.model._meta.get_field(spec).verbose_name)
            current = params.get('sort', '')
            query = params.copy()
            query['sort'] = f'-{spec}' if current == spec else spec
            query.pop('page', None)
            headers.append({'label': label[:1].upper() + label[1:], 'sort': '?' + query.urlencode(),
                            'direction': 'up' if current == spec else 'down' if current == f'-{spec}' else ''})
        else:
            label = spec[0] if isinstance(spec, (tuple, list)) else spec.replace('_', ' ').capitalize()
            headers.append({'label': label, 'sort': '', 'direction': ''})
    return headers


@login_required
def record_list(request, module, slug):
    resource = _resource(request, module, slug)
    queryset = _apply(resource, resource.visible(request.user), request.GET)
    columns = _columns(resource, request.user)
    page = Paginator(queryset, PAGE_SIZE).get_page(request.GET.get('page'))
    hidden = resource.hidden_fields(request.user)
    totals = [Cell(label, queryset.order_by().aggregate(total=Sum(name))['total'] or 0, 'money')
              for label, name in resource.totals if name not in hidden]
    context = {
        'resource': resource, 'page_title': resource.label_plural, 'module_info': modules.get(module),
        'headers': _headers(resource, columns, request.GET), 'page_obj': page, 'is_paginated': page.has_other_pages(),
        'rows': [{'object': obj, 'url': resource.url('detail', obj.pk), 'cells': [cell(obj, c) for c in columns]}
                 for obj in page],
        'filters': _filters(resource, request.GET), 'q': request.GET.get('q', ''), 'totals': totals,
        'date_from': request.GET.get('from', ''), 'date_to': request.GET.get('to', ''),
        'is_filtered': any(v for k, v in request.GET.items() if k not in ('page', 'sort')),
        'can_create': resource.can_create and resource.allowed(request.user, 'create'),
        'can_export': resource.allowed(request.user, 'export'), 'query': request.GET.urlencode(),
        'create_url': resource.url('create'),
    }
    partial = request.headers.get('HX-Request') and not request.headers.get('HX-History-Restore-Request')
    return render(request, 'erp/_table.html' if partial else 'erp/list.html', context)


@login_required
def record_export(request, module, slug, fmt):
    if fmt not in FORMATS:
        raise Http404
    resource = _resource(request, module, slug, 'export')
    queryset = _apply(resource, resource.visible(request.user, 'export'), request.GET)[:EXPORT_LIMIT]
    columns = _columns(resource, request.user)
    headers = [h['label'] for h in _headers(resource, columns, request.GET)]
    from apps.access import audit
    audit.record('export', user=request.user, module=module, changes={'resource': slug, 'format': fmt})
    return export_response(fmt, resource.label_plural, headers,
                           ([export_value(cell(obj, c)) for c in columns] for obj in queryset))


# ---------------------------------------------------------------- detail

def _children(request, resource, obj):
    sections = []
    for child in resource.children:
        related = get_resource(*child.resource)
        if related is None or not related.is_reachable(request.user):
            continue
        rows = related.visible(request.user).filter(**{child.fk: obj})
        columns = [c for c in _columns(related, request.user) if c != child.fk]
        sections.append({
            'label': child.label or related.label_plural, 'icon': related.icon, 'count': rows.count(),
            'headers': [h['label'] for h in _headers(related, columns, request.GET)],
            'rows': [{'url': related.url('detail', row.pk), 'cells': [cell(row, c) for c in columns]}
                     for row in rows[:50]],
            'add_url': f"{related.url('create')}?{child.fk}={obj.pk}&next={request.path}"
            if related.can_create and child.can_add(obj) and related.allowed(request.user, 'create') else '',
        })
    return sections


@login_required
def record_detail(request, module, slug, pk):
    resource = _resource(request, module, slug)
    obj = _object(request, resource, pk)
    hidden = resource.hidden_fields(request.user)
    names = resource.detail_fields or resource.fields or [
        f.name for f in resource.model._meta.fields if f.name != 'id']
    cells = [cell(obj, name) for name in names if not (isinstance(name, str) and name in hidden)]
    locked = resource.is_locked(obj)
    history = []
    if can(request.user, 'access.view_audit'):
        from django.contrib.contenttypes.models import ContentType

        from apps.access.models import AuditLog
        history = AuditLog.objects.filter(content_type=ContentType.objects.get_for_model(obj),
                                          object_id=str(obj.pk)).select_related('actor')[:15]
    return render(request, 'erp/detail.html', {
        'resource': resource, 'object': obj, 'page_title': str(obj), 'module_info': modules.get(module),
        'cells': [c for c in cells if c.kind != 'long'], 'long_cells': [c for c in cells if c.kind == 'long' and c.value],
        'children': _children(request, resource, obj), 'history': history, 'locked': locked,
        'actions': [{'action': a, 'url': resource.url('action', obj.pk, a.name)}
                    for a in resource.available_actions(request.user, obj)],
        'update_url': resource.url('update', obj.pk)
        if resource.can_update and not locked and resource.allowed(request.user, 'update', obj) else '',
        'delete_url': resource.url('delete', obj.pk)
        if resource.can_delete and not locked and resource.allowed(request.user, 'delete', obj) else '',
    })


@login_required
def record_file(request, module, slug, pk, field):
    """Stream a private file after the same checks as the record itself."""
    resource = _resource(request, module, slug)
    obj = _object(request, resource, pk)
    if field in resource.hidden_fields(request.user):
        raise PermissionDenied
    if not has_field(resource.model, field) or not isinstance(
            resource.model._meta.get_field(field), models.FileField):
        raise Http404
    return serve_field_file(getattr(obj, field))


def serve_field_file(field_file):
    if not field_file or not field_file.storage.exists(field_file.name):
        raise Http404
    name = field_file.name.rsplit('/', 1)[-1]
    response = FileResponse(field_file.open('rb'))
    # Only formats that cannot run script are shown inline.
    inline = name.lower().endswith(('.pdf', '.png', '.jpg', '.jpeg', '.webp', '.gif'))
    response['Content-Disposition'] = content_disposition_header(not inline, name)
    response['X-Content-Type-Options'] = 'nosniff'
    response['Cache-Control'] = 'private, no-store'
    return response


# ---------------------------------------------------------------- write

def _next(request, default):
    from django.utils.http import url_has_allowed_host_and_scheme
    target = request.POST.get('next') or request.GET.get('next') or ''
    if target and url_has_allowed_host_and_scheme(target, {request.get_host()}, require_https=request.is_secure()):
        return target
    return default


def _form_view(request, resource, obj=None):
    form_class = resource.get_form_class(request.user, obj)
    kwargs = {'instance': obj} if obj else {'initial': resource.get_initial(request)}
    posted = request.method == 'POST'
    form = form_class(request.POST if posted else None, request.FILES if posted else None, **kwargs)
    resource.prepare_form(form, request.user)
    formset = resource.get_formset(request, obj)
    if posted and form.is_valid() and (formset is None or formset.is_valid()):
        try:
            saved = resource.save(form, request.user, formset)
        except ValidationError as exc:
            if hasattr(exc, 'error_dict'):
                for name, errors in exc.error_dict.items():
                    form.add_error(name if name in form.fields else None, errors)
            else:
                form.add_error(None, exc)
        except IntegrityError:
            form.add_error(None, 'Cet enregistrement entre en conflit avec une donnée existante.')
        else:
            messages.success(request, f'« {saved} » enregistré.')
            return redirect(_next(request, resource.url('detail', saved.pk)))
    return render(request, 'erp/form.html', {
        'resource': resource, 'form': form, 'formset': formset, 'object': obj, 'next': _next(request, ''),
        'module_info': modules.get(resource.module),
        'page_title': f'Modifier — {obj}' if obj else f'Ajouter — {resource.label}',
        'cancel_url': _next(request, resource.url('detail', obj.pk) if obj else resource.url()),
    }, status=422 if request.method == 'POST' and request.headers.get('HX-Request') else 200)


@login_required
@require_http_methods(['GET', 'POST'])
def record_create(request, module, slug):
    resource = _resource(request, module, slug, 'create')
    if not resource.can_create:
        raise Http404
    return _form_view(request, resource)


@login_required
@require_http_methods(['GET', 'POST'])
def record_update(request, module, slug, pk):
    resource = _resource(request, module, slug)
    if not resource.can_update:
        raise Http404
    obj = _object(request, resource, pk)
    resource.authorize(request.user, 'update', obj)
    if resource.is_locked(obj):
        messages.error(request, 'Cet enregistrement est verrouillé et ne peut plus être modifié.')
        return redirect(resource.url('detail', obj.pk))
    return _form_view(request, resource, obj)


@login_required
@require_http_methods(['GET', 'POST'])
def record_delete(request, module, slug, pk):
    resource = _resource(request, module, slug)
    if not resource.can_delete:
        raise Http404
    obj = _object(request, resource, pk)
    resource.authorize(request.user, 'delete', obj)
    if request.method == 'POST':
        name = str(obj)
        try:
            resource.delete(obj, request.user)
        except ProtectedError as exc:
            related = sorted({str(o._meta.verbose_name_plural) for o in exc.protected_objects})
            messages.error(request, f"Suppression impossible : « {name} » est lié à {', '.join(related)}.")
            return redirect(resource.url('detail', pk))
        except ValidationError as exc:
            _errors(request, exc)
            return redirect(resource.url('detail', pk))
        messages.success(request, f'« {name} » supprimé.')
        return redirect(resource.url())
    return render(request, 'erp/confirm_delete.html', {
        'resource': resource, 'object': obj, 'page_title': 'Confirmer la suppression',
        'module_info': modules.get(module), 'cancel_url': resource.url('detail', obj.pk)})


@login_required
@require_http_methods(['GET', 'POST'])
def record_action(request, module, slug, pk, name):
    resource = _resource(request, module, slug)
    obj = _object(request, resource, pk)
    action = next((a for a in resource.actions if a.name == name), None)
    if action is None:
        raise Http404
    resource.authorize(request.user, action.permission, obj)
    detail = resource.url('detail', obj.pk)
    if not action.when(obj):
        messages.error(request, "Cette action n'est plus possible dans l'état actuel.")
        return redirect(detail)
    form = type('ActionForm', (forms.Form,), dict(action.fields(obj)) if action.fields else {})(
        request.POST if request.method == 'POST' else None, request.FILES if request.method == 'POST' else None)
    for form_field in form.fields.values():
        style_field(form_field)
    if request.method == 'POST' and (not form.fields or form.is_valid()):
        try:
            message = resource.run(action, obj, request.user, form.cleaned_data if form.fields else {})
        except ValidationError as exc:
            form.add_error(None, exc.messages) if form.fields else _errors(request, exc)
        else:
            if isinstance(message, HttpResponse):     # a page shown once, such as a new key
                return message
            messages.success(request, message or f'{action.label} : effectué.')
            return redirect(detail)
        if not form.fields:
            return redirect(detail)
    return render(request, 'erp/action.html', {
        'resource': resource, 'object': obj, 'action': action, 'form': form, 'page_title': action.label,
        'module_info': modules.get(module), 'cancel_url': detail})


# ---------------------------------------------------------------- board & calendar

@login_required
def record_board(request, module, slug):
    resource = _resource(request, module, slug)
    if not resource.board_field:
        raise Http404
    queryset = _apply(resource, resource.visible(request.user), request.GET)
    columns = {value: {'value': value, 'label': label, 'tone': TONES.get(value, 'slate'), 'cards': []}
               for value, label in resource.model._meta.get_field(resource.board_field).choices}
    specs = [c for c in _columns(resource, request.user)[1:5] if c != resource.board_field]
    for obj in queryset[:500]:
        column = columns.get(getattr(obj, resource.board_field))
        if column is not None:
            column['cards'].append({'object': obj, 'url': resource.url('detail', obj.pk),
                                    'move_url': resource.url('move', obj.pk),
                                    'cells': [cell(obj, c) for c in specs]})
    return render(request, 'erp/board.html', {
        'resource': resource, 'columns': columns.values(), 'page_title': f'{resource.label_plural} — tableau',
        'module_info': modules.get(module), 'filters': _filters(resource, request.GET), 'q': request.GET.get('q', ''),
        'can_move': resource.allowed(request.user, 'update'),
        'can_create': resource.can_create and resource.allowed(request.user, 'create'),
        'create_url': resource.url('create')})


@login_required
@require_POST
def record_move(request, module, slug, pk):
    resource = _resource(request, module, slug)
    obj = _object(request, resource, pk)
    resource.authorize(request.user, 'update', obj)
    value = request.POST.get('value', '')
    field = resource.board_field
    if not field or value not in dict(resource.model._meta.get_field(field).choices):
        raise Http404
    before = getattr(obj, field)
    try:
        resource.move(obj, value, request.user)
    except (ValidationError, PermissionDenied) as exc:
        text = ' '.join(getattr(exc, 'messages', None) or [str(exc)])
        return HttpResponse(text, status=409, content_type='text/plain; charset=utf-8')
    from apps.access import audit
    audit.record('move', obj, user=request.user, module=module, changes={field: [before, value]})
    return HttpResponse(status=204, headers={'HX-Trigger': json.dumps({'cga:toast': 'Déplacement enregistré'})})


@login_required
def record_calendar(request, module, slug):
    resource = _resource(request, module, slug)
    if not resource.calendar_field:
        raise Http404
    today = timezone.localdate()
    try:
        year, month = (int(part) for part in request.GET.get('month', '').split('-'))
        first = datetime.date(year, month, 1)
    except (ValueError, OverflowError):
        first = today.replace(day=1)
    weeks = pycalendar.Calendar().monthdatescalendar(first.year, first.month)
    field = resource.calendar_field
    is_datetime = isinstance(resource.model._meta.get_field(field), models.DateTimeField)
    lookup = f'{field}__date__range' if is_datetime else f'{field}__range'
    events = {}
    for obj in _apply(resource, resource.visible(request.user), request.GET).filter(
            **{lookup: (weeks[0][0], weeks[-1][-1])})[:1000]:
        day = getattr(obj, field)
        day = timezone.localtime(day).date() if is_datetime else day
        status = getattr(obj, resource.board_field or 'status', '')
        events.setdefault(day, []).append({'object': obj, 'url': resource.url('detail', obj.pk),
                                           'tone': TONES.get(status, 'slate')})
    previous = (first - datetime.timedelta(days=1)).replace(day=1)
    following = (first + datetime.timedelta(days=32)).replace(day=1)
    return render(request, 'erp/calendar.html', {
        'resource': resource, 'page_title': f'{resource.label_plural} — calendrier', 'first': first, 'today': today,
        'module_info': modules.get(module), 'previous': previous.strftime('%Y-%m'),
        'following': following.strftime('%Y-%m'),
        'weeks': [[{'date': d, 'in_month': d.month == first.month, 'events': events.get(d, [])} for d in week]
                  for week in weeks]})
