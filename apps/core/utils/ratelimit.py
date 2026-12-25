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

import time
from functools import wraps

from django.core.cache import cache
from django.http import HttpResponse

from apps.core.utils.ip import client_ip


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
                data = cache.get(cache_key)
                if data is None:
                    cache.set(cache_key, {'count': 1, 'start': time.time()}, period)
                else:
                    elapsed = time.time() - data['start']
                    if elapsed > period:
                        cache.set(cache_key, {'count': 1, 'start': time.time()}, period)
                    elif data['count'] >= max_requests:
                        return HttpResponse(
                            'Trop de requêtes. Veuillez réessayer plus tard.',
                            status=429,
                        )
                    else:
                        data['count'] += 1
                        cache.set(cache_key, data, period)
            except Exception:
                # If cache is unavailable, allow the request through
                pass

            return view_func(request, *args, **kwargs)

        return _wrapped

    return decorator
