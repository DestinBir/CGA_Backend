"""Web Push without a third-party package: message encryption (RFC 8291) and
sender identification, "VAPID" (RFC 8292). The push service relays the message
but cannot read it."""

import base64
import json
import os
import time
from urllib.parse import urlsplit

from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives.asymmetric.utils import decode_dss_signature
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.hkdf import HKDF
from django.conf import settings

from apps.integrations import http

# The browser supplies the address we call: only the browsers' own services are accepted.
HOSTS = ('fcm.googleapis.com', 'jmt17.google.com', 'push.services.mozilla.com', 'notify.windows.com', 'push.apple.com')
DAY = 86400


def encode(raw):
    return base64.urlsafe_b64encode(raw).rstrip(b'=').decode()


def decode(text):
    return base64.urlsafe_b64decode(text + '=' * (-len(text) % 4))


def _point(key):
    return key.public_key().public_bytes(serialization.Encoding.X962, serialization.PublicFormat.UncompressedPoint)


def _private(text):
    return ec.derive_private_key(int.from_bytes(decode(text), 'big'), ec.SECP256R1())


def new_private_key():
    return encode(ec.generate_private_key(ec.SECP256R1()).private_numbers().private_value.to_bytes(32, 'big'))


def enabled():
    return bool(settings.WEBPUSH_PRIVATE_KEY)


def public_key():
    return encode(_point(_private(settings.WEBPUSH_PRIVATE_KEY))) if enabled() else ''


def valid_endpoint(url):
    try:
        parts = urlsplit(url)
        port = parts.port
    except ValueError:
        return False
    host = parts.hostname or ''
    return (
        parts.scheme == 'https'
        and port in (None, 443)
        and not parts.username
        and len(url) <= 2000
        and url.isascii()
        and url.isprintable()
        and any(host == h or host.endswith(f'.{h}') for h in HOSTS)
    )


def valid_keys(p256dh, auth):
    try:
        ec.EllipticCurvePublicKey.from_encoded_point(ec.SECP256R1(), decode(p256dh))
        return len(decode(auth)) == 16
    except ValueError:
        return False


def encrypt(plaintext, p256dh, auth, *, sender=None, salt=None):
    receiver = decode(p256dh)
    sender = sender or ec.generate_private_key(ec.SECP256R1())
    salt = salt or os.urandom(16)
    shared = sender.exchange(ec.ECDH(), ec.EllipticCurvePublicKey.from_encoded_point(ec.SECP256R1(), receiver))

    def derive(secret, salt, info, length):
        return HKDF(algorithm=hashes.SHA256(), length=length, salt=salt, info=info).derive(secret)

    secret = derive(shared, decode(auth), b'WebPush: info\0' + receiver + _point(sender), 32)
    key = derive(secret, salt, b'Content-Encoding: aes128gcm\0', 16)
    nonce = derive(secret, salt, b'Content-Encoding: nonce\0', 12)
    header = salt + (4096).to_bytes(4, 'big') + bytes([65]) + _point(sender)
    return header + AESGCM(key).encrypt(nonce, plaintext + b'\x02', None)


def authorization(endpoint):
    parts, key = urlsplit(endpoint), _private(settings.WEBPUSH_PRIVATE_KEY)
    claims = {'aud': f'https://{parts.hostname}', 'exp': int(time.time()) + DAY // 2, 'sub': settings.WEBPUSH_CONTACT}
    token = '.'.join(
        encode(json.dumps(part, separators=(',', ':')).encode()) for part in ({'typ': 'JWT', 'alg': 'ES256'}, claims)
    )
    r, s = decode_dss_signature(key.sign(token.encode(), ec.ECDSA(hashes.SHA256())))
    return f'vapid t={token}.{encode(r.to_bytes(32, "big") + s.to_bytes(32, "big"))}, k={public_key()}'


def send(endpoint, p256dh, auth, payload):
    """HTTP status given by the push service."""
    body = encrypt(json.dumps(payload, ensure_ascii=False).encode(), p256dh, auth)
    status, _ = http.request(
        'POST',
        endpoint,
        body=body,
        headers={
            'Authorization': authorization(endpoint),
            'Content-Encoding': 'aes128gcm',
            'Content-Type': 'application/octet-stream',
            'TTL': str(DAY),
        },
    )
    return status
