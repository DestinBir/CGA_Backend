from django import forms
from django.core.exceptions import ValidationError

from apps.erp.resource import Action, Child, Resource, register, register_module

from . import services
from .models import Document, DocumentCategory, DocumentDecision, DocumentVersion

register_module('documents', 'Documents', 'fa-folder-tree', 45)


def note(required):
    return lambda d: {'note': forms.CharField(label='Commentaire', max_length=255, required=required)}


@register
class DocumentResource(Resource):
    module = 'documents'
    model, slug, noun, icon = Document, 'documents', 'document', 'fa-file-lines'
    list_display = ('title', 'category', 'owner', 'visibility', ('Version', 'version_label'), 'status', 'expires_on')
    list_filter = ('status', 'category', 'visibility', 'department')
    search_fields = ('title', 'description')
    select_related = ('category', 'owner', 'department')
    date_field = calendar_field = 'expires_on'
    fields = ('title', 'category', 'visibility', 'department', 'expires_on', 'description')
    detail_fields = ('title', 'category', 'status', 'owner', 'visibility', 'department', ('Version', 'version_label'), 'expires_on', 'description')
    extra_verbs = ('manage',)
    children = (Child(('documents', 'versions'), 'document'),)
    actions = (Action('submit', 'Soumettre', services.submit, 'create', lambda d: d.status in ('draft', 'rejected'), style='primary', icon='fa-paper-plane'),
               Action('approve', 'Approuver', services.approve, 'approve', lambda d: d.status == 'pending', fields=note(False), style='primary', icon='fa-check'),
               Action('reject', 'Refuser', services.reject, 'approve', lambda d: d.status == 'pending', fields=note(True), style='danger', icon='fa-xmark'),
               Action('archive', 'Archiver', services.archive, 'create', lambda d: d.status in ('approved', 'draft', 'rejected'), icon='fa-box-archive'))

    def scope(self, user, queryset):
        return queryset.filter(pk__in=services.visible(user))

    def before_save(self, obj, user, creating):
        if creating:
            obj.owner = user
        else:
            services.require_owner(obj, user)
        if obj.visibility == 'department' and not obj.department_id:
            raise ValidationError({'department': 'Choisissez le département destinataire.'})

    def delete(self, obj, user):
        services.require_owner(obj, user)
        super().delete(obj, user)


@register
class VersionResource(Resource):
    module = 'documents'
    model, slug, noun, icon = DocumentVersion, 'versions', 'document', 'fa-clock-rotate-left'
    list_display = (('Version', lambda v: f'v{v.number}'), 'document', 'file', 'note', 'uploaded_by', 'created_at')
    search_fields = ('document__title', 'note')
    select_related = ('document', 'uploaded_by')
    fields = ('document', 'file', 'note')
    detail_fields = ('document', ('Version', 'number'), 'file', 'note', 'uploaded_by', 'created_at', 'sha256')
    in_menu = can_update = can_delete = False
    children = (Child(('documents', 'decisions'), 'version'),)

    def scope(self, user, queryset):
        return queryset.filter(document__in=services.visible(user))

    def before_save(self, obj, user, creating):
        services.add_version(obj, user)


@register
class DecisionResource(Resource):
    module = 'documents'
    model, slug, noun, icon = DocumentDecision, 'decisions', 'document', 'fa-stamp'
    list_display = ('version', 'decision', 'note', 'decided_by', 'created_at')
    select_related = ('version__document', 'decided_by')
    detail_fields = list_display
    in_menu = can_create = can_update = can_delete = False

    def scope(self, user, queryset):
        return queryset.filter(version__document__in=services.visible(user))


@register
class CategoryResource(Resource):
    module = 'documents'
    model, slug, noun, icon = DocumentCategory, 'categories', 'category', 'fa-tags'
    list_display = ('name', 'description', 'requires_approval')
    fields = ('name', 'description', 'requires_approval')
