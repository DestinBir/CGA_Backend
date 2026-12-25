"""RFC 6238 time-based one-time passwords (SHA-1, 6 digits, 30 s)."""
import base64
import hashlib
import hmac
import secrets
import struct
import time
from urllib.parse import quote

from django.core.cache import cache
from django.db import transaction
from django.utils import timezone

from apps.core.utils.crypto import decrypt_secret, encrypt_secret

from .models import TwoFactorDevice

STEP = 30


def _code(secret, counter):
    key = base64.b32decode(secret + '=' * (-len(secret) % 8))
    digest = hmac.new(key, struct.pack('>Q', counter), hashlib.sha1).digest()
    offset = digest[-1] & 0x0F
    value = struct.unpack('>I', digest[offset:offset + 4])[0] & 0x7FFFFFFF
    return f'{value % 1_000_000:06d}'


def begin_setup(user):
    """Create (or restart) an unconfirmed device and return its secret once."""
    secret = base64.b32encode(secrets.token_bytes(20)).decode()
    TwoFactorDevice.objects.update_or_create(
        user=user, defaults={'encrypted_secret': encrypt_secret(secret), 'confirmed_at': None, 'last_counter': 0})
    return secret


def pending_secret(user):
    """Secret of a setup in progress. Never returned once the device is confirmed."""
    device = TwoFactorDevice.objects.filter(user=user, confirmed_at=None).first()
    return decrypt_secret(bytes(device.encrypted_secret)) if device else None


def is_enabled(user):
    return TwoFactorDevice.objects.filter(user=user, confirmed_at__isnull=False).exists()


def _digest(code):
    return hashlib.sha256(code.encode()).hexdigest()


def new_recovery_codes(user, amount=8):
    """Replace the recovery codes. They are shown once and stored hashed."""
    codes = [base64.b32encode(secrets.token_bytes(10)).decode() for _ in range(amount)]
    TwoFactorDevice.objects.filter(user=user).update(recovery_hashes=[_digest(c) for c in codes])
    return ['-'.join((c[:4], c[4:8], c[8:12], c[12:])) for c in codes]


@transaction.atomic
def use_recovery_code(user, code):
    device = TwoFactorDevice.objects.select_for_update().filter(user=user, confirmed_at__isnull=False).first()
    digest = _digest((code or '').replace('-', '').replace(' ', '').upper())
    if device is None or digest not in device.recovery_hashes:
        return False
    device.recovery_hashes = [h for h in device.recovery_hashes if h != digest]
    device.save(update_fields=['recovery_hashes'])
    return True


def qr_svg(text):
    from reportlab.graphics.barcode.qr import QrCodeWidget
    code = QrCodeWidget(text).qr
    code.make()
    size = code.getModuleCount()
    path = ''.join(f'M{x},{y}h1v1h-1z' for y in range(size) for x in range(size) if code.isDark(y, x))
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="-3 -3 {size + 6} {size + 6}" role="img" '
            f'aria-label="Code QR"><path fill="#fff" d="M-3-3h{size + 6}v{size + 6}h-{size + 6}z"/>'
            f'<path fill="#0f172a" d="{path}"/></svg>')


def provisioning_uri(user, secret):
    label = quote(f'CGA Enterprise:{user.get_username()}')
    return f'otpauth://totp/{label}?secret={secret}&issuer=CGA%20Enterprise'


@transaction.atomic
def verify(user, code, *, at=None):
    """Accept a one-step clock drift and never accept the same code twice."""
    device = TwoFactorDevice.objects.select_for_update().filter(user=user).first()
    code = (code or '').replace(' ', '')
    if device is None or len(code) != 6 or not code.isdigit():
        return False
    secret = decrypt_secret(bytes(device.encrypted_secret))
    if not secret:        # an empty key would make the codes predictable
        return False
    now = int((at or time.time()) // STEP)
    for counter in (now - 1, now, now + 1):
        if counter > device.last_counter and hmac.compare_digest(_code(secret, counter), code):
            device.last_counter = counter
            device.confirmed_at = device.confirmed_at or timezone.now()
            device.save(update_fields=['last_counter', 'confirmed_at'])
            return True
    return False


# ---------------------------------------------------------------- guessing limit
# Counted per account, so starting the login again does not give more tries.
ATTEMPTS, WINDOW = 6, 15 * 60


def attempt_allowed(user):
    """Count one try; six wrong codes block the second factor for a quarter of an hour."""
    key = f'two-factor:{user.pk}'
    cache.add(key, 0, WINDOW)
    try:
        return cache.incr(key) <= ATTEMPTS
    except ValueError:      # expired between the two calls
        cache.set(key, 1, WINDOW)
        return True


def clear_attempts(user):
    cache.delete(f'two-factor:{user.pk}')
