import os

from django.core.validators import FileExtensionValidator
from django.db import models
from django.utils import timezone

from core.utils.validators import validate_document_size


class Document(models.Model):
    """Central repository document, optionally linked to a client or project."""

    CATEGORY_CHOICES = [
        ('contract', 'Contrat'),
        ('invoice', 'Facture'),
        ('report', 'Rapport'),
        ('proposal', 'Proposition'),
        ('legal', 'Document légal'),
        ('hr', 'Ressources humaines'),
        ('marketing', 'Marketing'),
        ('financial', 'Financier'),
        ('other', 'Autre'),
    ]

    title = models.CharField(max_length=200, verbose_name='Titre')
    category = models.CharField(
        max_length=20, choices=CATEGORY_CHOICES, default='other', verbose_name='Catégorie'
    )
    description = models.TextField(blank=True, verbose_name='Description')
    tags = models.CharField(
        max_length=200, blank=True, help_text='Séparer par des virgules', verbose_name='Mots-clés'
    )
    file = models.FileField(
        upload_to='documents/%Y/%m/',
        validators=[
            FileExtensionValidator(allowed_extensions=[
                'pdf', 'doc', 'docx', 'xls', 'xlsx', 'ppt', 'pptx',
                'txt', 'csv', 'odt', 'ods', 'odp', 'jpg', 'jpeg', 'png',
                'zip', 'rar', '7z',
            ]),
            validate_document_size,
        ],
        verbose_name='Fichier',
    )
    client = models.ForeignKey(
        'clients.Client', on_delete=models.SET_NULL, null=True, blank=True,
        related_name='central_documents', verbose_name='Client',
    )
    project = models.ForeignKey(
        'projects.Project', on_delete=models.SET_NULL, null=True, blank=True,
        related_name='central_documents', verbose_name='Projet',
    )
    uploaded_by = models.ForeignKey(
        'accounts.User', on_delete=models.SET_NULL, null=True, blank=True,
        related_name='uploaded_documents', verbose_name='Téléversé par',
    )
    uploaded_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    is_archived = models.BooleanField(default=False, verbose_name='Archivé')
    archived_at = models.DateTimeField(null=True, blank=True, verbose_name='Archivé le')
    archived_by = models.ForeignKey(
        'accounts.User', on_delete=models.SET_NULL, null=True, blank=True,
        related_name='archived_documents', verbose_name='Archivé par',
    )

    class Meta:
        ordering = ['-uploaded_at']
        verbose_name = 'Document'
        verbose_name_plural = 'Documents'

    def __str__(self):
        return self.title

    @property
    def file_extension(self):
        return os.path.splitext(self.file.name)[1].lstrip('.').lower() if self.file else ''

    @property
    def file_size(self):
        try:
            return self.file.size
        except (OSError, ValueError):
            return 0

    @property
    def file_size_display(self):
        size = self.file_size
        if size >= 1024 * 1024:
            return f'{size / (1024 * 1024):.1f} Mo'
        if size >= 1024:
            return f'{size / 1024:.0f} Ko'
        return f'{size} o'

    def get_tags_list(self):
        return [t.strip() for t in self.tags.split(',') if t.strip()]

    def archive(self, user=None):
        self.is_archived = True
        self.archived_at = timezone.now()
        self.archived_by = user
        self.save(update_fields=['is_archived', 'archived_at', 'archived_by'])

    def unarchive(self):
        self.is_archived = False
        self.archived_at = None
        self.archived_by = None
        self.save(update_fields=['is_archived', 'archived_at', 'archived_by'])
