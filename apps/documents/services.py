from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.db.models import Q

from apps.notifications.models import Category
from apps.notifications.services import notify, users_allowed

from .models import Document, DocumentDecision

MANAGE = 'documents.manage_document'


def visible(user):
    if user.is_superuser or user.allows(MANAGE):
        return Document.objects.all()
    department = getattr(getattr(user, 'employee', None), 'department_id', None)
    shared = Q(visibility='company')
    if department:
        shared |= Q(visibility='department', department=department)
    rule = Q(owner=user) | (Q(status='approved') & shared)
    if user.allows('documents.approve_document'):
        rule |= Q(status='pending')
    return Document.objects.filter(rule)


def require_owner(document, user):
    if document.owner_id != user.pk and not user.is_superuser and not user.allows(MANAGE):
        raise PermissionDenied('Seul le propriétaire peut modifier ce document.')


@transaction.atomic
def add_version(version, user):
    """A new file restarts the approval: what was approved is not what is now attached."""
    document = Document.objects.select_for_update().get(pk=version.document_id)
    require_owner(document, user)
    last = document.versions.first()
    version.number, version.uploaded_by, version.sha256 = (last.number + 1 if last else 1), user, version.fingerprint()
    if last and last.sha256 == version.sha256:
        raise ValidationError({'file': 'Ce fichier est identique à la version actuelle.'})
    document.status = 'draft' if document.category.requires_approval else 'approved'
    document.save()


def submit(document, user):
    require_owner(document, user)
    if document.current is None:
        raise ValidationError('Ajoutez un fichier avant de soumettre.')
    document.status = 'pending'
    document.save()
    from apps.erp.resource import get_resource
    notify(users_allowed('documents.approve_document', exclude=user), 'Document à approuver', str(document), category=Category.APPROVAL,
           link=get_resource('documents', 'documents').url('detail', document.pk))
    return 'Document soumis.'


@transaction.atomic
def decide(document, user, decision, note=''):
    if document.owner_id == user.pk and not user.is_superuser:
        raise PermissionDenied('Une autre personne doit approuver votre document.')
    document.status = decision
    document.save()
    DocumentDecision.objects.create(version=document.current, decision=decision, note=note, decided_by=user)
    from apps.erp.resource import get_resource
    notify([document.owner], f'Document {document.get_status_display().lower()}', f'{document} {note}'.strip(), category=Category.APPROVAL,
           link=get_resource('documents', 'documents').url('detail', document.pk))
    return 'Décision enregistrée.'


def approve(document, user, note=''):
    return decide(document, user, 'approved', note)


def reject(document, user, note):
    return decide(document, user, 'rejected', note)


def archive(document, user):
    require_owner(document, user)
    document.status = 'archived'
    document.save()
    return 'Document archivé.'
