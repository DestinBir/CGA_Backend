"""Probe for load balancers and containers. It says what is down, never why: the reason goes to the log."""
import logging

from django.core.cache import cache
from django.db import connection
from django.http import JsonResponse
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_safe

logger = logging.getLogger(__name__)


def database():
    with connection.cursor() as cursor:
        cursor.execute('SELECT 1')


def shared_cache():
    cache.set('health', 'ok', 10)
    if cache.get('health') != 'ok':
        raise RuntimeError('the cache does not keep values')


@never_cache
@require_safe
def health(request):
    checks = {}
    for name, check in (('database', database), ('cache', shared_cache)):
        try:
            check()
            checks[name] = 'ok'
        except Exception:
            logger.exception('Health check failed: %s', name)
            checks[name] = 'down'
    healthy = all(value == 'ok' for value in checks.values())
    return JsonResponse({'status': 'ok' if healthy else 'down', **checks}, status=200 if healthy else 503)
