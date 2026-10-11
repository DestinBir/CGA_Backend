"""Central HTML-to-PDF rendering.

Uses ``xhtml2pdf`` (pip-only, no system libraries required) so PDF generation
works on hosting where WeasyPrint's native dependencies (Pango/Cairo) cannot be
installed. When ``xhtml2pdf`` is missing or fails, a dependency-free minimal
PDF writer is used as a last resort so downloads never crash.
"""

import logging
import os
from io import BytesIO

from django.conf import settings
from django.utils.html import strip_tags

logger = logging.getLogger(__name__)


def _escape_pdf_text(value):
    return (
        str(value)
        .replace('\\', '\\\\')
        .replace('(', '\\(')
        .replace(')', '\\)')
    )


def simple_pdf(lines, title='Document', landscape=False):
    """Build a minimal, valid PDF from plain text lines (no dependencies)."""
    lines = [str(line) for line in lines if str(line).strip()]
    width, height = (842, 595) if landscape else (595, 842)
    y_start = height - 60
    content = ['BT', '/F1 16 Tf', f'50 {y_start} Td', f'({_escape_pdf_text(title)}) Tj', '/F1 11 Tf']
    for line in lines:
        content.append('T*')
        content.append(f'({_escape_pdf_text(line)}) Tj')
    content.append('ET')
    stream = '\n'.join(content).encode('latin-1', errors='replace')

    objects = [
        b'1 0 obj << /Type /Catalog /Pages 2 0 R >> endobj\n',
        b'2 0 obj << /Type /Pages /Count 1 /Kids [3 0 R] >> endobj\n',
        (
            f'3 0 obj << /Type /Page /Parent 2 0 R /MediaBox [0 0 {width} {height}] '
            '/Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >> endobj\n'
        ).encode(),
        b'4 0 obj << /Length ' + str(len(stream)).encode() + b' >> stream\n' + stream + b'\nendstream endobj\n',
        b'5 0 obj << /Type /Font /Subtype /Type1 /BaseFont /Helvetica >> endobj\n',
    ]

    result = bytearray(b'%PDF-1.4\n%\xe2\xe3\xcf\xd3\n')
    offsets = [0]
    for obj in objects:
        offsets.append(len(result))
        result.extend(obj)
    xref_offset = len(result)
    result.extend(f'xref\n0 {len(offsets)}\n'.encode())
    result.extend(b'0000000000 65535 f \n')
    for offset in offsets[1:]:
        result.extend(f'{offset:010d} 00000 n \n'.encode())
    result.extend(
        f'trailer << /Size {len(offsets)} /Root 1 0 R >>\nstartxref\n{xref_offset}\n%%EOF'.encode()
    )
    return bytes(result)


def _fallback_pdf(html_string, title='Document'):
    text = strip_tags(html_string or '')
    lines = [line.strip() for line in text.splitlines()]
    lines = [line for line in lines if line]
    return simple_pdf(lines[:80], title=title)


def _candidate_static_paths(name):
    yield os.path.join(str(settings.STATIC_ROOT), name)
    for directory in getattr(settings, 'STATICFILES_DIRS', []):
        yield os.path.join(str(directory), name)


def _resolve_uri(uri):
    """Map a relative template asset URL to a local file path when possible."""
    if not uri:
        return uri
    if uri.startswith(('http://', 'https://', 'file://', 'data:')):
        return uri
    if uri.startswith('/static/'):
        name = uri[len('/static/'):]
        for candidate in _candidate_static_paths(name):
            if os.path.isfile(candidate):
                return candidate
    if uri.startswith('/media/'):
        candidate = os.path.join(str(settings.MEDIA_ROOT), uri[len('/media/'):])
        if os.path.isfile(candidate):
            return candidate

    relative = uri.lstrip('/')
    for base in (str(settings.MEDIA_ROOT), str(settings.BASE_DIR)):
        candidate = os.path.join(base, relative)
        if os.path.isfile(candidate):
            return candidate
    return uri


def _link_callback(base_url):
    def callback(uri, rel):
        resolved = _resolve_uri(uri)
        if resolved != uri:
            return resolved
        if base_url and not uri.startswith(('http://', 'https://', '/', 'data:')):
            return base_url.rstrip('/') + '/' + uri
        return uri

    return callback


def html_to_pdf(html_string, base_url=None, title='Document'):
    """Render an HTML string to PDF bytes.

    Tries ``xhtml2pdf`` first and transparently falls back to a minimal
    text-based PDF if the library is unavailable or errors out.
    """
    try:
        from xhtml2pdf import pisa
    except Exception as exc:  # pragma: no cover - depends on environment
        logger.warning('xhtml2pdf unavailable (%s); using fallback PDF renderer', exc)
        return _fallback_pdf(html_string, title=title)

    buffer = BytesIO()
    try:
        result = pisa.CreatePDF(
            src=html_string,
            dest=buffer,
            encoding='utf-8',
            link_callback=_link_callback(base_url),
        )
        if result.err:
            logger.warning('xhtml2pdf reported %s error(s); using fallback PDF renderer', result.err)
            return _fallback_pdf(html_string, title=title)
    except Exception as exc:  # pragma: no cover - depends on environment
        logger.warning('xhtml2pdf failed (%s); using fallback PDF renderer', exc)
        return _fallback_pdf(html_string, title=title)

    data = buffer.getvalue()
    if not data:
        return _fallback_pdf(html_string, title=title)
    return data
