import ipaddress

from django.conf import settings


def client_ip(request):
    """Address of the caller. ``X-Forwarded-For`` is written by whoever sends the
    request, so it is read only behind ``TRUSTED_PROXY_COUNT`` known proxies."""
    proxies = getattr(settings, 'TRUSTED_PROXY_COUNT', 0)
    if proxies:
        chain = [part.strip() for part in request.META.get('HTTP_X_FORWARDED_FOR', '').split(',') if part.strip()]
        if len(chain) >= proxies:
            return _valid(chain[-proxies])
    return _valid(request.META.get('REMOTE_ADDR'))


def _valid(value):
    try:
        return str(ipaddress.ip_address(value or ''))
    except ValueError:
        return None
