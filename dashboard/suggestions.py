import re

from django import forms
from django.apps import apps
from django.core import signing
from django.core.exceptions import FieldDoesNotExist
from django.db import models
from django.forms import BaseModelFormSet

TOKEN_SALT = 'dashboard.field-suggestions'
SECRET_NAME = re.compile(r'password|passwd|secret|token|credential|api.?key|private.?key|smtp', re.I)

MODEL_ACCESS = {
    'clients.client': 'can_manage_crm',
    'projects.project': 'can_manage_projects',
    'services.service': 'can_manage_services',
    'services.servicecarousel': 'can_manage_services',
    'finance.invoice': 'can_manage_finance',
    'finance.invoicelineitem': 'can_manage_finance',
    'finance.proforma': 'can_manage_finance',
    'finance.proformalineitem': 'can_manage_finance',
    'finance.payment': 'can_manage_finance',
    'finance.expense': 'can_manage_finance',
    'finance.transaction': 'can_manage_finance',
    'finance.award': 'can_manage_finance',
    'website.partner': 'can_manage_content',
    'website.homepage': 'can_manage_content',
    'website.testimonial': 'can_manage_content',
    'website.teammember': 'can_manage_content',
    'website.technology': 'can_manage_content',
    'website.portfolioproject': 'can_manage_content',
    'website.legalpage': 'can_manage_content',
    'website.newsletter': 'can_manage_content',
    'website.joblisting': 'can_manage_content',
    'internships.internship': 'internship_staff',
    'internships.intern': 'internship_staff',
    'accounts.user': 'user',
    'dashboard.conversation': 'conversation',
    'dashboard.message': 'message',
    'dashboard.notification': 'notification',
}

RELATED_FIELDS = {
    'finance.invoice': {
        'client_name': ('clients.client', 'name'),
        'client_email': ('clients.client', 'email'),
        'client_phone': ('clients.client', 'phone'),
    },
    'finance.proforma': {
        'client_name': ('clients.client', 'name'),
        'client_email': ('clients.client', 'email'),
        'client_phone': ('clients.client', 'phone'),
    },
}


def allowed_queryset(user, model_label):
    permission = MODEL_ACCESS.get(model_label)
    if not user.is_authenticated or not permission:
        return None
    model = apps.get_model(model_label)
    queryset = model._default_manager.all()
    if permission == 'user':
        return queryset if user.can_manage_users else queryset.filter(pk=user.pk)
    if permission == 'conversation':
        return queryset.filter(participants=user)
    if permission == 'message':
        return queryset.filter(conversation__participants=user)
    if permission == 'notification':
        return queryset.filter(user=user)
    if permission == 'internship_staff':
        return queryset if user.role in ('admin', 'direction', 'marketing', 'project_manager') else None
    return queryset if getattr(user, permission, False) else None


def eligible_field(form, name, field):
    model = form._meta.model
    if not model or SECRET_NAME.search(name) or field.disabled:
        return False
    if not isinstance(field.widget, (forms.TextInput, forms.Textarea)):
        return False
    if isinstance(field.widget, (forms.HiddenInput, forms.PasswordInput, forms.NumberInput)):
        return False
    try:
        model_field = model._meta.get_field(name)
    except FieldDoesNotExist:
        return False
    return isinstance(model_field, (models.CharField, models.TextField)) and not model_field.choices


def prepare_form(form, user):
    if not isinstance(form, forms.ModelForm):
        return
    label = form._meta.model._meta.label_lower
    if allowed_queryset(user, label) is None:
        return
    for name, field in form.fields.items():
        related = RELATED_FIELDS.get(label, {}).get(name)
        if related and allowed_queryset(user, related[0]) is not None and not field.disabled:
            target_model, target_field = related
        elif eligible_field(form, name, field):
            target_model, target_field = label, name
        else:
            continue
        field.widget.attrs['data-suggestion-token'] = signing.dumps(
            {'user': user.pk, 'model': target_model, 'field': target_field}, salt=TOKEN_SALT,
            compress=True,
        )


def prepare_formset(formset, user):
    if not isinstance(formset, BaseModelFormSet):
        return
    # Formsets construct empty_form on demand; use an instance-local form class
    # so newly added inline forms receive the same attributes.
    formset.form = type('SuggestionForm', (formset.form,), {})
    prototype = formset.form()
    prepare_form(prototype, user)
    formset.form.base_fields = prototype.fields
    for form in formset.forms:
        prepare_form(form, user)
