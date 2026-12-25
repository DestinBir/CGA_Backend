"""
Shared file-upload validators.

Usage in a model::

    from apps.core.utils.validators import validate_document_size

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


SIGNATURES = {
    'pdf': (b'%PDF-',), 'png': (b'\x89PNG\r\n\x1a\n',), 'jpg': (b'\xff\xd8\xff',), 'jpeg': (b'\xff\xd8\xff',),
    'webp': (b'RIFF',), 'zip': (b'PK\x03\x04',), 'docx': (b'PK\x03\x04',), 'xlsx': (b'PK\x03\x04',), 'pptx': (b'PK\x03\x04',),
    'odt': (b'PK\x03\x04',), 'ods': (b'PK\x03\x04',), 'odp': (b'PK\x03\x04',),
    'doc': (b'\xd0\xcf\x11\xe0',), 'xls': (b'\xd0\xcf\x11\xe0',), 'ppt': (b'\xd0\xcf\x11\xe0',),
}


def validate_file_signature(file):
    """A renamed file is refused: the first bytes must match the extension."""
    expected = SIGNATURES.get(file.name.rsplit('.', 1)[-1].lower()) if file else None
    if not expected:
        return
    position = file.tell() if hasattr(file, 'tell') else 0
    file.seek(0)
    start = file.read(8)
    file.seek(position)
    if not start.startswith(expected):
        raise ValidationError('Le contenu du fichier ne correspond pas à son extension.')
