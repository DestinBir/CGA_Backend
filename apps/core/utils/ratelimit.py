"""
Simple per-IP rate-limiting decorator backed by Django's cache framework.

Usage::

    from apps.core.utils.ratelimit import rate_limit

    @rate_limit(key='contact', max_requests=5, period=60)
    def my_view(request):
        ...

The decorator returns HTTP 429 when the limit is exceeded.
Falls back to allowing the request if the cache backend is unavailable.
"""

from __future__ import annotations

import logging
from functools import wraps

from django.core.cache import cache
from django.http import HttpResponse

from apps.core.utils.ip import client_ip

logger = logging.getLogger(__name__)


def _get_client_ip(request) -> str:
    return client_ip(request) or '0.0.0.0'


def rate_limit(key: str, max_requests: int = 10, period: int = 60):
    """
    Decorator that limits *max_requests* POST requests per *period* seconds
    from the same IP for the given *key* namespace.
    """

    def decorator(view_func):
        @wraps(view_func)
        def _wrapped(request, *args, **kwargs):
            if request.method != 'POST':
                return view_func(request, *args, **kwargs)

            ip = _get_client_ip(request)
            cache_key = f'ratelimit:{key}:{ip}'

            try:
                # add() then incr() are atomic: parallel requests cannot share one count.
                if cache.add(cache_key, 1, period):
                    count = 1
                else:
                    count = cache.incr(cache_key)
            except ValueError:      # the window ended between the two calls
                count = 1
            except Exception:
                logger.exception('Rate limit not applied: the cache is unavailable')
                count = 1
            if count > max_requests:
                return HttpResponse('Trop de requêtes. Veuillez réessayer plus tard.', status=429)

            return view_func(request, *args, **kwargs)

        return _wrapped

    return decorator
