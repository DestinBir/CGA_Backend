"""Public-site visit tracking.

Excludes noise (static assets, API calls, AJAX, dashboard/admin traffic) and
resolves the visitor country from the IP address using a cached lookup.
"""

import hashlib
import ipaddress
import logging

from django.core.cache import cache

logger = logging.getLogger(__name__)

TRACKING_EXCLUDED_PREFIXES = (
    '/static/',
    '/media/',
    '/admin/',
    '/dashboard/',
    '/accounts/',
    '/api/',
    '/favicon',
    '/robots.txt',
    '/sitemap',
    '/cgi-bin/',
    '/.well-known/',
)

TRACKING_EXCLUDED_SUFFIXES = (
    '.ico', '.png', '.jpg', '.jpeg', '.gif', '.webp', '.svg', '.bmp',
    '.css', '.js', '.map', '.woff', '.woff2', '.ttf', '.eot',
    '.txt', '.xml', '.json', '.pdf',
)

GEO_CACHE_TIMEOUT = 60 * 60 * 24 * 30  # 30 days
DEDUPE_TIMEOUT = 60 * 30  # 30 minutes
GEO_API_URL = 'http://ip-api.com/json/{ip}'


def is_trackable(path):
    """Return True when a request path should count as a public visit."""
    lowered = path.lower()
    if any(lowered.startswith(prefix) for prefix in TRACKING_EXCLUDED_PREFIXES):
        return False
    if any(lowered.endswith(suffix) for suffix in TRACKING_EXCLUDED_SUFFIXES):
        return False
    return True


def filter_public_visits(queryset):
    """Exclude non-public paths from a ``Visite`` queryset.

    Historical rows may contain dashboard or asset requests recorded before
    tracking was restricted to the public site.
    """
    from django.db.models import Q

    noise = Q()
    for prefix in TRACKING_EXCLUDED_PREFIXES:
        noise |= Q(page_url__istartswith=prefix)
    for suffix in TRACKING_EXCLUDED_SUFFIXES:
        noise |= Q(page_url__iendswith=suffix)
    return queryset.exclude(noise)


def client_ip(request):
    forwarded = request.META.get('HTTP_X_FORWARDED_FOR')
    if forwarded:
        return forwarded.split(',')[0].strip()
    return request.META.get('REMOTE_ADDR')


def _is_private_ip(ip):
    if not ip:
        return True
    try:
        return ipaddress.ip_address(ip).is_private
    except ValueError:
        return True


def _cache_get(key):
    try:
        return cache.get(key)
    except Exception:
        return None


def _cache_set(key, value, timeout):
    try:
        cache.set(key, value, timeout)
    except Exception:
        pass


def resolve_country(ip):
    """Return a ``(country_name, country_code)`` tuple for an IP address."""
    if _is_private_ip(ip):
        return '', ''

    cache_key = f'visit_geo:{ip}'
    cached = _cache_get(cache_key)
    if cached is not None:
        return tuple(cached)

    country, code = '', ''
    try:
        import requests

        response = requests.get(
            GEO_API_URL.format(ip=ip),
            params={'fields': 'status,country,countryCode'},
            timeout=2,
        )
        payload = response.json()
        if payload.get('status') == 'success':
            country = (payload.get('country') or '').strip()
            code = (payload.get('countryCode') or '').strip().upper()[:3]
    except Exception as exc:  # network hiccups must never break a request
        logger.debug('Geolocation lookup failed for %s: %s', ip, exc)

    _cache_set(cache_key, (country, code), GEO_CACHE_TIMEOUT)
    return country, code


def should_dedupe(session_key, path):
    """Return True when this session already viewed ``path`` recently."""
    digest = hashlib.md5(path.encode('utf-8')).hexdigest()
    key = f'visit_seen:{session_key}:{digest}'
    if _cache_get(key):
        return True
    _cache_set(key, True, DEDUPE_TIMEOUT)
    return False
