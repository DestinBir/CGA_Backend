"""
Shared file-upload validators.

Usage in a model::

    from core.utils.validators import validate_document_size

    class MyModel(models.Model):
        file = models.FileField(upload_to='docs/', validators=[validate_document_size])
"""

from django.core.exceptions import ValidationError


def validate_document_size(file):
    """Reject documents larger than 10 MB."""
    max_size = 10 * 1024 * 1024  # 10 MB
    if file and file.size > max_size:
        raise ValidationError('Le fichier ne doit pas dépasser 10 Mo.')


def validate_image_size(file):
    """Reject images larger than 5 MB."""
    max_size = 5 * 1024 * 1024  # 5 MB
    if file and file.size > max_size:
        raise ValidationError('L\'image ne doit pas dépasser 5 Mo.')
