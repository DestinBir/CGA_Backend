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


def _get_fernet():
    """Lazy-initialise a Fernet instance keyed from SECRET_KEY."""
    global _fernet
    if _fernet is not None:
        return _fernet

    try:
        from cryptography.fernet import Fernet
    except ImportError:
        logger.warning(
            'cryptography package is not installed. '
            'Sensitive field encryption is DISABLED. '
            'Install it with: pip install cryptography'
        )
        return None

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
    f = _get_fernet()
    if f is None:
        # Fallback: store as-is if cryptography is unavailable (dev only)
        return plaintext.encode()
    return f.encrypt(plaintext.encode())


def decrypt_secret(ciphertext: Optional[bytes]) -> str:
    """Decrypt ciphertext bytes back to a plaintext string."""
    if not ciphertext:
        return ''
    f = _get_fernet()
    if f is None:
        # Fallback: assume it was stored as plaintext
        return ciphertext.decode() if isinstance(ciphertext, bytes) else str(ciphertext)
    try:
        return f.decrypt(ciphertext).decode()
    except Exception:
        # Might be an old plaintext value — return as-is
        return ciphertext.decode() if isinstance(ciphertext, bytes) else str(ciphertext)
