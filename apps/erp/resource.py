"""Declarative back-office resources.

A module describes its records once in ``resources.py``; the engine provides
list, filters, search, detail, forms, workflow actions, board, calendar and
exports. Every entry point goes through the permission service, row scoping
and the audit trail, so a module cannot forget one of them.
"""
from dataclasses import dataclass, field
from typing import Callable

from django import forms
from django.core.exceptions import FieldDoesNotExist, PermissionDenied
from django.db import models, transaction
from django.db.models import Q
from django.urls import reverse
from django.utils import timezone

from apps.access import audit
from apps.access.services import authorize, can, effective, object_rule_ids

registry: dict[tuple[str, str], 'Resource'] = {}
by_model: dict[type, 'Resource'] = {}


@dataclass
class ModuleInfo:
    slug: str
    label: str
    icon: str
    order: int = 100
    description: str = ''
    links: list = field(default_factory=list)  # (label, url name, icon, permission)


modules: dict[str, ModuleInfo] = {}


def register_module(slug, label, icon, order=100, description='', links=()):
    modules[slug] = ModuleInfo(slug, label, icon, order, description, list(links))


@dataclass
class Action:
    """A business operation on one record, delegated to a service function."""
    name: str
    label: str
    handler: Callable            # handler(obj, user, **form_data) -> message or None
    permission: str              # verb ("approve") or full codename
    when: Callable = lambda obj: True
    fields: Callable | None = None   # fields(obj) -> {name: forms.Field}
    style: str = 'secondary'
    icon: str = 'fa-bolt'
    confirm: str = ''


@dataclass
class Child:
    resource: tuple[str, str]
    fk: str
    label: str = ''
    can_add: Callable = lambda obj: True


@dataclass
class Inline:
    """Rows of a dependent record edited on the parent's form."""
    model: type
    fk: str
    fields: tuple
    label: str = ''
    extra: int = 2


class Resource:
    model = None
    module = ''
    slug = ''
    noun = ''                    # permission noun, defaults to the slug
    icon = 'fa-folder'
    description = ''
    in_menu = True
    list_display = ()
    list_filter = ()
    search_fields = ()
    date_field = None
    ordering = None
    select_related = ()
    fields = ()
    form_class = None
    detail_fields = None
    children = ()
    inline = None
    actions = ()
    sensitive = {}               # field -> codename needed to see or edit it
    sensitive_module = False     # flag generated permissions as sensitive
    board_field = None
    calendar_field = None
    totals = ()
    can_create = can_update = can_delete = True
    extra_verbs = ()
    help_text = ''
    title = title_plural = ''    # when the model itself has no French name

    def __init__(self):
        self.noun = self.noun or self.slug.replace('-', '_')
        self.meta = self.model._meta

    # ------------------------------------------------------------ naming & permissions
    @property
    def label(self):
        return self.title or str(self.meta.verbose_name)

    @property
    def label_plural(self):
        return self.title_plural or str(self.meta.verbose_name_plural)

    def code(self, verb):
        return verb if '.' in verb else f'{self.module}.{verb}_{self.noun}'

    def verbs(self):
        verbs = ['view', 'export']
        verbs += ['create'] if self.can_create else []
        verbs += ['update'] if self.can_update else []
        verbs += ['delete'] if self.can_delete else []
        verbs += list(self.extra_verbs)
        verbs += [a.permission for a in self.actions if '.' not in a.permission]
        return list(dict.fromkeys(verbs))

    def allowed(self, user, verb, obj=None):
        return can(user, self.code(verb), obj)

    def authorize(self, user, verb, obj=None):
        authorize(user, self.code(verb), obj)

    def is_reachable(self, user):
        return self.allowed(user, 'view') or bool(object_rule_ids(user, self.code('view'), self.model)[0])

    # ------------------------------------------------------------ rows
    def get_queryset(self):
        queryset = self.model._default_manager.all()
        if self.select_related:
            queryset = queryset.select_related(*self.select_related)
        return queryset.order_by(*self.ordering) if self.ordering else queryset

    def scope(self, user, queryset):
        """Restrict rows for users holding the permission. Override per module."""
        return queryset

    def visible(self, user, verb='view'):
        queryset = self.get_queryset()
        if user.is_superuser:
            return queryset
        code = self.code(verb)
        if code in effective(user).denied:
            return queryset.none()
        granted, denied = object_rule_ids(user, code, self.model)
        allowed = Q(pk__in=granted)
        if can(user, code):
            allowed |= Q(pk__in=self.scope(user, self.model._default_manager.all()).order_by().values('pk'))
        return queryset.filter(allowed).exclude(pk__in=denied)

    def is_locked(self, obj):
        """True when the record is part of history and must not be edited or deleted."""
        return False

    def hidden_fields(self, user):
        return {name for name, code in self.sensitive.items() if not can(user, code)}

    # ------------------------------------------------------------ forms & writes
    def get_form_class(self, user, obj=None):
        hidden = self.hidden_fields(user)
        if self.form_class:
            base, names = self.form_class, [f for f in self.form_class._meta.fields if f not in hidden]
        else:
            base, names = forms.ModelForm, [f for f in self.fields if f not in hidden]
        return forms.modelform_factory(self.model, form=base, fields=names)

    def get_formset(self, request, instance=None):
        if self.inline is None:
            return None
        rows = self.inline
        factory = forms.inlineformset_factory(self.model, rows.model, fk_name=rows.fk, fields=rows.fields,
                                              extra=rows.extra if instance else rows.extra + 1, can_delete=True)
        formset = factory(request.POST if request.method == 'POST' else None, instance=instance, prefix='rows')
        for form in formset:
            self.prepare_form(form, request.user)
        formset.blank = formset.empty_form
        self.prepare_form(formset.blank, request.user)
        return formset

    def get_initial(self, request):
        initial = {}
        for name in request.GET:
            if name in self.get_form_class(request.user).base_fields:
                initial[name] = request.GET[name]
        return initial

    def prepare_form(self, form, user):
        """Style widgets and hide related records the user may not see."""
        for name, form_field in form.fields.items():
            style_field(form_field)
            queryset = getattr(form_field, 'queryset', None)
            if queryset is not None:
                related = by_model.get(queryset.model)
                if related and type(related).scope is not Resource.scope and not user.is_superuser:
                    allowed = Q(pk__in=related.scope(user, queryset.model._default_manager.all()).order_by().values('pk'))
                    current = getattr(form.instance, f'{name}_id', None)
                    form_field.queryset = queryset.filter(allowed | Q(pk=current))
        return form

    def before_save(self, obj, user, creating):
        """Hook for derived values. Runs inside the transaction."""

    def after_save(self, obj, user, creating):
        """Hook for side effects. Runs inside the transaction."""

    @transaction.atomic
    def save(self, form, user, formset=None):
        creating = form.instance.pk is None
        self.authorize(user, 'create' if creating else 'update', None if creating else form.instance)
        if not creating and self.is_locked(self.model._default_manager.get(pk=form.instance.pk)):
            raise PermissionDenied('Cet enregistrement est verrouillé.')
        changes = audit.field_changes(form)
        obj = form.save(commit=False)
        if creating:
            for name in ('created_by', 'recorded_by', 'uploaded_by'):
                if has_field(self.model, name) and getattr(obj, f'{name}_id') is None:
                    setattr(obj, name, user)
        if has_field(self.model, 'updated_by'):
            obj.updated_by = user
        self.before_save(obj, user, creating)
        obj.save()
        form.save_m2m()
        if formset is not None:
            formset.instance = obj
            formset.save()
            if formset.has_changed():
                changes['lignes'] = [None, f'{obj_rows(self, obj)} ligne(s)']
        self.after_save(obj, user, creating)
        audit.record('create' if creating else 'update', obj, user=user, module=self.module, changes=changes)
        return obj

    @transaction.atomic
    def delete(self, obj, user):
        self.authorize(user, 'delete', obj)
        if self.is_locked(obj):
            raise PermissionDenied('Cet enregistrement est verrouillé.')
        audit.record('delete', obj, user=user, module=self.module)
        obj.delete()

    @transaction.atomic
    def run(self, action, obj, user, data):
        self.authorize(user, action.permission, obj)
        # Re-read under lock: two people may click the same button at once.
        obj = self.model._default_manager.select_for_update().get(pk=obj.pk)
        if not action.when(obj):
            raise PermissionDenied("Cette action n'est plus possible dans l'état actuel.")
        message = action.handler(obj, user, **data)
        audit.record(action.name, obj, user=user, module=self.module, changes=data)
        return message

    def move(self, obj, value, user):
        """Board drag-and-drop. Override to route through a service."""
        setattr(obj, self.board_field, value)
        obj.full_clean()
        obj.save()

    def available_actions(self, user, obj):
        return [a for a in self.actions if a.when(obj) and self.allowed(user, a.permission, obj)]

    # ------------------------------------------------------------ urls
    def url(self, name='list', *args):
        return reverse(f'erp:{name}', args=[self.module, self.slug, *args])


def obj_rows(resource, obj):
    return resource.inline.model._default_manager.filter(**{resource.inline.fk: obj}).count()


def register(cls):
    resource = cls()
    key = (resource.module, resource.slug)
    if key in registry:
        raise ValueError(f'Resource {key} registered twice')
    registry[key] = resource
    by_model.setdefault(resource.model, resource)
    return cls


def get_resource(module, slug):
    return registry.get((module, slug))


def has_field(model, name):
    try:
        model._meta.get_field(name)
        return True
    except FieldDoesNotExist:
        return False


def style_field(form_field):
    widget = form_field.widget
    if isinstance(form_field, forms.DateTimeField):
        form_field.widget = forms.DateTimeInput(attrs={'type': 'datetime-local'}, format='%Y-%m-%dT%H:%M')
        form_field.input_formats = ['%Y-%m-%dT%H:%M', '%Y-%m-%dT%H:%M:%S', '%Y-%m-%d %H:%M:%S', '%Y-%m-%d %H:%M']
    elif isinstance(form_field, forms.DateField):
        form_field.widget = forms.DateInput(attrs={'type': 'date'}, format='%Y-%m-%d')
        form_field.input_formats = ['%Y-%m-%d', '%d/%m/%Y']
    elif isinstance(form_field, forms.TimeField):
        form_field.widget = forms.TimeInput(attrs={'type': 'time'}, format='%H:%M')
    elif isinstance(widget, forms.Textarea):
        widget.attrs.setdefault('rows', 4)
    if not isinstance(form_field.widget, (forms.CheckboxInput, forms.CheckboxSelectMultiple, forms.RadioSelect)):
        form_field.widget.attrs.setdefault('class', 'form-control')
    form_field.widget.is_required = form_field.required


# ---------------------------------------------------------------- cell rendering

STATUS_TONES = {
    'green': {'active', 'approved', 'paid', 'done', 'completed', 'accepted', 'posted', 'won', 'published', 'production',
              'present', 'issued', 'passed', 'success', 'delivered', 'signed', 'open', 'selected', 'sent', 'healthy'},
    'amber': {'pending', 'submitted', 'review', 'in_progress', 'trial', 'partial', 'partially_paid', 'late', 'medium',
              'testing', 'planned', 'scheduled', 'interview', 'negotiation', 'offer', 'past_due', 'high', 'on_leave',
              'maintenance', 'retrying', 'shortlisted', 'interview_scheduled', 'interviewed', 'offer_sent', 'degraded'},
    'red': {'rejected', 'cancelled', 'overdue', 'absent', 'lost', 'failed', 'revoked', 'expired', 'critical', 'blocked',
            'suspended', 'terminated', 'reversed', 'discontinued', 'withdrawn', 'down', 'bounced'},
    'blue': {'draft', 'new', 'todo', 'idea', 'research', 'development', 'qualified', 'contacted', 'proposal', 'low'},
}
TONES = {value: tone for tone, values in STATUS_TONES.items() for value in values}


@dataclass
class Cell:
    label: str
    value: object
    kind: str = 'text'
    tone: str = 'slate'
    name: str = ''


def cell(obj, spec):
    """Resolve ``'field'`` or ``('Label', 'attr' | callable)`` on a record."""
    if isinstance(spec, (tuple, list)):
        label, accessor = spec
        value = accessor(obj) if callable(accessor) else obj
        if not callable(accessor):
            for part in accessor.split('__'):
                value = getattr(value, part, None) if value is not None else None
            if callable(value):
                value = value()
        return Cell(label, value, kind_of(value), name=accessor if isinstance(accessor, str) else '')
    try:
        model_field = obj._meta.get_field(spec)
    except FieldDoesNotExist:
        value = getattr(obj, spec, None)
        value = value() if callable(value) else value
        return Cell(spec.replace('_', ' ').capitalize(), value, kind_of(value), name=spec)
    label = str(model_field.verbose_name)
    label = label[:1].upper() + label[1:]
    value = getattr(obj, spec)
    if getattr(model_field, 'choices', None):
        return Cell(label, getattr(obj, f'get_{spec}_display')(), 'badge', TONES.get(value, 'slate'), spec)
    if model_field.many_to_many:
        return Cell(label, ', '.join(str(item) for item in value.all()), 'text', name=spec)
    if isinstance(model_field, models.FileField):
        return Cell(label, value, 'file' if value else 'text', name=spec)
    if isinstance(model_field, models.URLField):
        return Cell(label, value, 'url' if value else 'text', name=spec)
    if isinstance(model_field, models.TextField):
        return Cell(label, value, 'long', name=spec)
    return Cell(label, value, kind_of(value), name=spec)


def kind_of(value):
    import datetime
    from decimal import Decimal
    if isinstance(value, bool):
        return 'bool'
    if isinstance(value, datetime.datetime):
        return 'datetime'
    if isinstance(value, datetime.date):
        return 'date'
    if isinstance(value, Decimal):
        return 'money'
    if isinstance(value, models.Model):
        return 'link' if type(value) in by_model else 'text'
    return 'text'


def export_value(item):
    if item.value is None:
        return ''
    if item.kind == 'bool':
        return 'Oui' if item.value else 'Non'
    if item.kind == 'datetime':
        return timezone.localtime(item.value).strftime('%Y-%m-%d %H:%M')
    if item.kind in ('money', 'date'):
        return item.value
    if isinstance(item.value, (int, float)):
        return item.value
    return str(item.value)
