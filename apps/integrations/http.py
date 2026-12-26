"""Outgoing calls to addresses typed by users. The host is resolved once, refused
when one of its addresses is internal, and the connection is made to these very
addresses so a DNS answer cannot change in between."""
import ipaddress
import socket
from urllib.parse import urlsplit

import urllib3

TIMEOUT = urllib3.Timeout(connect=5, read=10)
MAX_BODY = 2048
MAX_ADDRESSES = 3


class UnsafeAddress(ValueError):
    pass


def resolve(host, port):
    """Checked addresses, IPv4 first: many networks announce IPv6 without carrying it."""
    try:
        found = {info[4][0] for info in socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)}
    except socket.gaierror as error:
        raise UnsafeAddress('Adresse introuvable.') from error
    for address in found:
        ip = ipaddress.ip_address(address.split('%')[0])
        ip = getattr(ip, 'ipv4_mapped', None) or ip
        if not ip.is_global or ip.is_multicast:
            raise UnsafeAddress('Adresse interne refusée.')
    return sorted(found, key=lambda address: (':' in address, address))[:MAX_ADDRESSES]


def request(method, url, *, body=None, headers=None):
    """Returns (status, first bytes). Redirects are not followed."""
    parts = urlsplit(url)
    if parts.scheme not in ('https', 'http') or not parts.hostname or parts.username:
        raise UnsafeAddress('Adresse invalide.')
    secure = parts.scheme == 'https'
    port = parts.port or (443 if secure else 80)
    addresses = resolve(parts.hostname, port)
    target = (parts.path or '/') + (f'?{parts.query}' if parts.query else '')
    headers = {'Host': parts.netloc, 'User-Agent': 'CGA-Enterprise/1.0', **(headers or {})}
    for position, address in enumerate(addresses, 1):
        try:
            return _call(method, address, port, target, parts.hostname, secure, body, headers)
        except (urllib3.exceptions.NewConnectionError, urllib3.exceptions.ConnectTimeoutError):     # nothing was sent yet
            if position == len(addresses):
                raise


def _call(method, address, port, target, host, secure, body, headers):
    options = {'timeout': TIMEOUT, 'retries': False, 'maxsize': 1}
    pool = (urllib3.HTTPSConnectionPool(address, port, server_hostname=host, assert_hostname=host,
                                        cert_reqs='CERT_REQUIRED', **options)
            if secure else urllib3.HTTPConnectionPool(address, port, **options))
    with pool:
        response = pool.urlopen(method, target, body=body, headers=headers, redirect=False, preload_content=False,
                                assert_same_host=False)
        try:
            return response.status, response.read(MAX_BODY)
        finally:
            response.release_conn()


def probe(url):
    """(health, detail) for a monitored address."""
    try:
        status, _ = request('GET', url)
    except UnsafeAddress as error:
        return 'down', str(error)
    except urllib3.exceptions.HTTPError as error:
        return 'down', type(error).__name__
    if status < 400:
        return 'healthy', f'HTTP {status}'
    return ('degraded' if status < 500 else 'down'), f'HTTP {status}'
