"""
Lightweight Fernet encryption helpers for sensitive fields (e.g. SMTP passwords).

The encryption key is derived from Django's SECRET_KEY so no extra secrets
need to be managed.  Fernet guarantees authenticity + confidentiality.

Usage in a model::

    from apps.core.utils.crypto import encrypt_secret, decrypt_secret

    class MyModel(models.Model):
        _encrypted_field = models.BinaryField(null=True)

        @property
        def secret(self):
            return decrypt_secret(self._encrypted_field)

        @secret.setter
        def secret(self, value):
            self._encrypted_field = encrypt_secret(value)
"""

from __future__ import annotations

import base64
import hashlib
import logging
from typing import Optional

from django.conf import settings

logger = logging.getLogger(__name__)

_fernet = None
FERNET_PREFIX = b'gAAAA'


def _get_fernet():
    """Lazy-initialise a Fernet instance keyed from SECRET_KEY."""
    global _fernet
    if _fernet is not None:
        return _fernet

    from cryptography.fernet import Fernet  # required: without it nothing sensitive is stored

    secret_key = getattr(settings, 'SECRET_KEY', '')
    # Derive a 32-byte base64 key from the Django secret
    derived = hashlib.sha256(secret_key.encode()).digest()
    fernet_key = base64.urlsafe_b64encode(derived)
    _fernet = Fernet(fernet_key)
    return _fernet


def encrypt_secret(plaintext: str) -> Optional[bytes]:
    """Encrypt a plaintext string.  Returns ciphertext bytes (Fernet token)."""
    if not plaintext:
        return None
    return _get_fernet().encrypt(plaintext.encode())


def decrypt_secret(ciphertext: Optional[bytes]) -> str:
    """Plaintext of a stored secret, or '' when it cannot be read.

    Callers must treat '' as "no secret". A token made with another SECRET_KEY is
    never returned as if it were the secret itself.
    """
    if not ciphertext:
        return ''
    raw = ciphertext.encode() if isinstance(ciphertext, str) else bytes(ciphertext)
    if not raw.startswith(FERNET_PREFIX):
        return raw.decode()      # saved before encryption existed; encrypted at the next save
    from cryptography.fernet import InvalidToken
    try:
        return _get_fernet().decrypt(raw).decode()
    except InvalidToken:
        logger.error('A stored secret cannot be decrypted. Was DJANGO_SECRET_KEY changed? Enter it again.')
        return ''
