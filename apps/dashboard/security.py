import ipaddress
import logging
import math
from datetime import timedelta

from django.conf import settings
from django.contrib.auth.signals import user_logged_in, user_login_failed
from django.db import transaction
from django.db.models import Q
from django.dispatch import receiver
from django.http import HttpResponse
from django.utils import timezone

from .models import LoginIPState, SecurityEvent

logger = logging.getLogger(__name__)


def client_ip(request):
    try:
        return str(ipaddress.ip_address(request.META.get('REMOTE_ADDR', '')))
    except ValueError:
        return None


def record_login_failure(request):
    ip = client_ip(request)
    if ip is None:
        logger.warning('Échec de connexion sans adresse IP valide.')
        SecurityEvent.objects.create(kind=SecurityEvent.Kind.LOGIN_FAILURE)
        return

    now = timezone.now()
    with transaction.atomic():
        state, _ = LoginIPState.objects.select_for_update().get_or_create(
            ip_address=ip,
            defaults={'window_started_at': now},
        )
        if state.blocked_until and state.blocked_until > now:
            return
        if state.blocked_until or now - state.window_started_at >= timedelta(seconds=settings.SECURITY_LOGIN_WINDOW_SECONDS):
            state.failures = 0
            state.window_started_at = now
            state.blocked_until = None
        state.failures += 1
        if state.failures >= settings.SECURITY_LOGIN_FAILURE_LIMIT:
            state.blocked_until = now + timedelta(seconds=settings.SECURITY_LOGIN_BLOCK_SECONDS)
        state.save(update_fields=['failures', 'window_started_at', 'blocked_until'])
        SecurityEvent.objects.create(kind=SecurityEvent.Kind.LOGIN_FAILURE, ip_address=ip)


@receiver(user_login_failed, dispatch_uid='dashboard.security.login_failed')
def login_failed(sender, credentials, request, **kwargs):
    if request is not None:
        record_login_failure(request)


@receiver(user_logged_in, dispatch_uid='dashboard.security.logged_in')
def login_succeeded(sender, request, user, **kwargs):
    if request is None:
        return
    ip = client_ip(request)
    SecurityEvent.objects.create(kind=SecurityEvent.Kind.LOGIN_SUCCESS, user=user, ip_address=ip)
    if ip:
        now = timezone.now()
        LoginIPState.objects.filter(ip_address=ip).filter(
            Q(blocked_until__isnull=True) | Q(blocked_until__lte=now),
        ).update(failures=0, window_started_at=now, blocked_until=None)


class SecurityMonitoringMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        if response.status_code == 403:
            user = getattr(request, 'user', None)
            SecurityEvent.objects.create(
                kind=SecurityEvent.Kind.ACCESS_DENIED,
                ip_address=client_ip(request),
                user=user if user and user.is_authenticated else None,
            )
        return response

    def process_view(self, request, view_func, view_args, view_kwargs):
        if request.method != 'POST' or request.resolver_match.view_name not in ('accounts:login', 'admin:login'):
            return None
        ip = client_ip(request)
        if ip is None:
            logger.error('Connexion refusée : adresse IP du client absente ou invalide.')
            return HttpResponse('Connexion temporairement indisponible.', status=503)
        now = timezone.now()
        state = LoginIPState.objects.filter(ip_address=ip, blocked_until__gt=now).first()
        if state:
            SecurityEvent.objects.create(kind=SecurityEvent.Kind.LOGIN_BLOCKED, ip_address=ip)
            response = HttpResponse('Trop de tentatives de connexion. Réessayez plus tard.', status=429)
            response['Retry-After'] = str(max(1, math.ceil((state.blocked_until - now).total_seconds())))
            return response
        return None
