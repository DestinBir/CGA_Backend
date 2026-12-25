import hmac
import time
from datetime import timedelta

from django.core.cache import cache
from django.utils import timezone
from rest_framework.authentication import BaseAuthentication, get_authorization_header
from rest_framework.exceptions import AuthenticationFailed
from rest_framework.permissions import BasePermission
from rest_framework.throttling import BaseThrottle

from apps.core.utils.ip import client_ip

from .models import ApiKey

FAILURES = 20        # wrong keys per address and per 5 minutes


class ApiKeyAuthentication(BaseAuthentication):
    keyword = 'Api-Key'

    def authenticate(self, request):
        header = get_authorization_header(request).split()
        if not header or header[0].decode('latin-1').lower() != self.keyword.lower():
            return None
        bucket = f'api-failures:{client_ip(request)}'
        if cache.get(bucket, 0) >= FAILURES:
            raise AuthenticationFailed('Trop de clés invalides. Réessayez plus tard.')
        raw = header[1].decode('latin-1') if len(header) == 2 else ''
        key = ApiKey.objects.select_related('client__product').filter(prefix=raw[:12]).first()
        if key is None or not hmac.compare_digest(key.key_hash, ApiKey.digest(raw)) or key.status != 'Active' or not key.client.is_active:
            cache.add(bucket, 0, 300)
            cache.incr(bucket)
            raise AuthenticationFailed('Clé API invalide.')
        now = timezone.now()
        if key.last_used_at is None or now - key.last_used_at > timedelta(minutes=1):
            ApiKey.objects.filter(pk=key.pk).update(last_used_at=now)
        return key.client, key

    def authenticate_header(self, request):
        return self.keyword


class HasScope(BasePermission):
    """Every view names its scope; a view that forgets is closed."""
    message = "Cette clé n'a pas le droit requis."

    def has_permission(self, request, view):
        scopes = getattr(view, 'scopes', {})
        needed = scopes.get('GET' if request.method in ('GET', 'HEAD', 'OPTIONS') else request.method)
        return request.auth is not None and needed is not None and needed in request.user.scopes


class ClientThrottle(BaseThrottle):
    """Fixed one-minute window per client, shared by all of its keys."""

    def allow_request(self, request, view):
        if request.auth is None:
            return True
        window = int(time.time() // 60)
        bucket = f'api-rate:{request.user.pk}:{window}'
        cache.add(bucket, 0, 120)
        used = cache.incr(bucket)
        request._request.api_rate = (request.user.rate_limit, max(request.user.rate_limit - used, 0))
        return used <= request.user.rate_limit

    def wait(self):
        return 60 - int(time.time()) % 60
