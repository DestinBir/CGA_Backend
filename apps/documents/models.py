import hashlib

from django.conf import settings
from django.core.validators import FileExtensionValidator
from django.db import models

from apps.access.models import AppendOnlyModel
from apps.organization.models import Stamped
from apps.core.utils.validators import validate_document_size, validate_file_signature

USER = settings.AUTH_USER_MODEL
FILES = [FileExtensionValidator(['pdf', 'doc', 'docx', 'xls', 'xlsx', 'ppt', 'pptx', 'odt', 'ods', 'odp', 'txt', 'csv', 'jpg', 'jpeg', 'png', 'zip']),
         validate_document_size, validate_file_signature]


class DocumentCategory(Stamped):
    name = models.CharField('Nom', max_length=150, unique=True)
    description = models.CharField('Description', max_length=255, blank=True)
    requires_approval = models.BooleanField('Approbation obligatoire', default=False)

    class Meta:
        ordering = ['name']
        verbose_name = 'Catégorie de document'
        verbose_name_plural = 'Catégories de document'

    def __str__(self):
        return self.name


class Document(Stamped):
    STATUS = [('draft', 'Brouillon'), ('pending', 'À approuver'), ('approved', 'En vigueur'), ('rejected', 'Refusé'), ('archived', 'Archivé')]
    VISIBILITY = [('private', 'Propriétaire seulement'), ('department', 'Département'), ('company', "Toute l'entreprise")]
    title = models.CharField('Titre', max_length=200)
    category = models.ForeignKey(DocumentCategory, on_delete=models.PROTECT, related_name='documents', verbose_name='Catégorie')
    owner = models.ForeignKey(USER, on_delete=models.PROTECT, related_name='owned_documents', editable=False, verbose_name='Propriétaire')
    visibility = models.CharField('Visible par', max_length=20, choices=VISIBILITY, default='private')
    department = models.ForeignKey('internships.Department', on_delete=models.PROTECT, null=True, blank=True, related_name='documents', verbose_name='Département')
    description = models.TextField('Description', blank=True)
    status = models.CharField('Statut', max_length=20, choices=STATUS, default='draft', editable=False)
    expires_on = models.DateField('Expire le', null=True, blank=True)

    class Meta:
        ordering = ['title']
        verbose_name = 'Document'
        verbose_name_plural = 'Documents'

    def __str__(self):
        return self.title

    @property
    def current(self):
        return self.versions.first()

    @property
    def version_label(self):
        return f'v{self.current.number}' if self.current else 'aucun fichier'


class DocumentVersion(models.Model):
    document = models.ForeignKey(Document, on_delete=models.CASCADE, related_name='versions', verbose_name='Document')
    number = models.PositiveIntegerField('Version', editable=False)
    file = models.FileField('Fichier', upload_to='documents/library/%Y/%m/', validators=FILES)
    sha256 = models.CharField('Empreinte SHA-256', max_length=64, editable=False)
    note = models.CharField('Changement', max_length=255, blank=True)
    uploaded_by = models.ForeignKey(USER, on_delete=models.SET_NULL, null=True, editable=False, related_name='+', verbose_name='Déposée par')
    created_at = models.DateTimeField('Déposée le', auto_now_add=True)

    class Meta:
        ordering = ['-number']
        verbose_name = 'Version de document'
        verbose_name_plural = 'Versions de document'
        constraints = [models.UniqueConstraint(fields=['document', 'number'], name='doc_unique_version')]

    def __str__(self):
        return f'{self.document} v{self.number}'

    def fingerprint(self):
        digest = hashlib.sha256()
        self.file.seek(0)
        for chunk in self.file.chunks():
            digest.update(chunk)
        self.file.seek(0)
        return digest.hexdigest()


class DocumentDecision(AppendOnlyModel):
    DECISIONS = [('approved', 'Approuvé'), ('rejected', 'Refusé')]
    version = models.ForeignKey(DocumentVersion, on_delete=models.CASCADE, related_name='decisions', verbose_name='Version')
    decision = models.CharField('Décision', max_length=10, choices=DECISIONS)
    note = models.CharField('Commentaire', max_length=255, blank=True)
    decided_by = models.ForeignKey(USER, on_delete=models.SET_NULL, null=True, related_name='+', verbose_name='Par')
    created_at = models.DateTimeField('Date', auto_now_add=True)

    class Meta:
        ordering = ['-created_at', '-pk']
        verbose_name = 'Décision sur document'
        verbose_name_plural = 'Décisions sur documents'

    def __str__(self):
        return f'{self.get_decision_display()} — {self.version}'
