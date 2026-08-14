from io import BytesIO

import logging

from django.core.files.base import ContentFile
from django.template.loader import render_to_string

logger = logging.getLogger(__name__)


def _escape_pdf_text(value):
    return str(value).replace('\\', '\\\\').replace('(', '\\(').replace(')', '\\)')


def _simple_pdf(lines, title='Certificat'):
    content = ['BT', '/F1 18 Tf', '50 780 Td', f'({_escape_pdf_text(title)}) Tj', '/F1 12 Tf']
    for line in lines:
        content.append('T*')
        content.append(f'({_escape_pdf_text(line)}) Tj')
    content.append('ET')
    stream = '\n'.join(content).encode('latin-1', errors='replace')
    objects = [
        b'1 0 obj << /Type /Catalog /Pages 2 0 R >> endobj\n',
        b'2 0 obj << /Type /Pages /Count 1 /Kids [3 0 R] >> endobj\n',
        b'3 0 obj << /Type /Page /Parent 2 0 R /MediaBox [0 0 842 595] /Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >> endobj\n',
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
    result.extend(f'trailer << /Size {len(offsets)} /Root 1 0 R >>\nstartxref\n{xref_offset}\n%%EOF'.encode())
    return bytes(result)


def render_certificate_pdf(certificate, request=None):
    try:
        from . import certificate_render
        return certificate_render.render_pdf_bytes(certificate)
    except Exception as exc:
        logger.warning('Rendu cairo du certificat impossible (%s), fallback weasyprint.', exc)

    base_url = None
    if request:
        base_url = request.build_absolute_uri('/')
    html = render_to_string('internships/certificate_pdf.html', {'certificate': certificate})
    try:
        from weasyprint import HTML
    except ImportError:
        return _simple_pdf([
            f'Certificat de stage: {certificate.certificate_number}',
            f'Stagiaire: {certificate.intern.full_name}',
            f'Stage: {certificate.intern.internship.title}',
            f'Departement: {certificate.intern.internship.department.name}',
            f'Emis le: {certificate.issue_date:%d/%m/%Y}',
            f'UUID: {certificate.uuid}',
        ])
    return HTML(string=html, base_url=base_url).write_pdf()


def render_certificate_png(certificate):
    from . import certificate_render
    return certificate_render.render_png_bytes(certificate)


def attach_certificate_pdf(certificate, request=None):
    pdf_bytes = render_certificate_pdf(certificate, request=request)
    filename = f'{certificate.certificate_number}.pdf'
    certificate.pdf.save(filename, ContentFile(pdf_bytes), save=True)
    return certificate.pdf
