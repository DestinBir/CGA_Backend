from django import forms
from django.utils import timezone

from apps.erp.resource import style_field

from .models import Effect, Permission, Role


class Styled:
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for item in self.fields.values():
            style_field(item)


class Expiring(Styled, forms.Form):
    expires_at = forms.DateTimeField(label='Expire le', required=False, help_text='Vide : sans limite.')

    def clean_expires_at(self):
        value = self.cleaned_data['expires_at']
        if value and value <= timezone.now():
            raise forms.ValidationError("La date d'expiration doit être dans le futur.")
        return value


class RoleForm(Styled, forms.ModelForm):
    class Meta:
        model = Role
        fields = ('name', 'description', 'is_active')
        widgets = {'description': forms.Textarea(attrs={'rows': 3})}


class AssignRoleForm(Expiring):
    role = forms.ModelChoiceField(Role.objects.filter(is_active=True), label='Rôle')
    field_order = ('role', 'expires_at')


def _choices(permissions):
    from apps.erp.resource import modules
    groups = {}
    for p in permissions:
        info = modules.get(p.module)
        groups.setdefault(info.label if info else p.module.capitalize(), []).append((p.codename, p.name))
    return [('', '— Choisir —')] + sorted(groups.items())


class PermissionField(forms.ChoiceField):
    def clean(self, value):
        return Permission.objects.get(codename=super().clean(value))


class OverrideForm(Expiring):
    permission = PermissionField(label='Permission')
    effect = forms.ChoiceField(label='Effet', choices=Effect.choices)
    reason = forms.CharField(label='Motif', max_length=255)
    field_order = ('permission', 'effect', 'reason', 'expires_at')

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['permission'].choices = _choices(Permission.objects.all())


class ObjectRuleForm(Expiring):
    """A rule on one record: only permissions attached to a kind of record are offered."""
    permission = PermissionField(label='Permission')
    record = forms.IntegerField(label='Enregistrement', widget=forms.Select)
    effect = forms.ChoiceField(label='Effet', choices=Effect.choices)
    field_order = ('permission', 'record', 'effect', 'expires_at')

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['permission'].choices = _choices(Permission.objects.filter(codename__in=resource_codes()))


def resource_codes():
    """{codename: resource} for every permission that concerns a record."""
    from apps.erp.resource import registry
    codes = {}
    for resource in registry.values():
        for verb in resource.verbs():
            if verb != 'create':
                codes.setdefault(resource.code(verb), resource)
    return codes


class CodeForm(Styled, forms.Form):
    code = forms.CharField(label='Code à 6 chiffres', max_length=40, widget=forms.TextInput(attrs={
        'autocomplete': 'one-time-code', 'autofocus': True, 'placeholder': '123456'}))
