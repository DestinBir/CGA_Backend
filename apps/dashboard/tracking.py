"""Public-site visit tracking.

Excludes noise (static assets, API calls, AJAX, dashboard/admin traffic) and
resolves the visitor country from the IP address using a cached lookup.
"""

import hashlib
import ipaddress
import logging

from django.core.cache import cache

from apps.core.utils.ip import client_ip  # noqa: F401  (re-exported for the middleware)

logger = logging.getLogger(__name__)

TRACKING_EXCLUDED_PREFIXES = (
    '/static/',
    '/media/',
    '/admin/',
    '/dashboard/',
    '/accounts/',
    '/api/',
    '/erp/',
    '/health/',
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


def network_of(ip):
    """First address of the network (/24 or /48): enough for a country, not for a person."""
    address = ipaddress.ip_address(ip)
    prefix = 24 if address.version == 4 else 48
    return str(ipaddress.ip_network(f'{address}/{prefix}', strict=False).network_address)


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
            GEO_API_URL.format(ip=network_of(ip)),
            params={'fields': 'status,country,countryCode'},
            timeout=2,
        )
        payload = response.json()
        if payload.get('status') == 'success':
            country = (payload.get('country') or '').strip()
            code = (payload.get('countryCode') or '').strip().upper()[:3]
    except Exception as exc:  # network hiccups must never break a request
        logger.debug('Geolocation lookup failed: %s', type(exc).__name__)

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
