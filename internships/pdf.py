from io import BytesIO

import logging

from django.core.files.base import ContentFile
from django.template.loader import render_to_string

logger = logging.getLogger(__name__)


def _escape_pdf_text(value):
    return str(value).replace('\\', '\\\\').replace('(', '\\(').replace(')', '\\)')


def _simple_pdf(lines, title='Certificat'):
    content_lines = ['BT', '/F1 18 Tf', '50 780 Td', f'({_escape_pdf_text(title)}) Tj', '/F1 12 Tf']
    for line in lines:
        content_lines.append('T*')
        content_lines.append(f'({_escape_pdf_text(line)}) Tj')
    content_lines.append('ET')
    stream = '\n'.join(content_lines).encode('latin-1', errors='replace')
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
        logger.warning('Rendu cairo du certificat impossible (%s), tentative alternatives.', exc)

    base_url = None
    if request:
        base_url = request.build_absolute_uri('/')
    html_string = render_to_string('internships/certificate_pdf.html', {'certificate': certificate})

    # Try xhtml2pdf
    try:
        from xhtml2pdf import pisa
        from io import BytesIO
        pdf = BytesIO()
        pisa_status = pisa.CreatePDF(html_string, dest=pdf, encoding='utf-8')
        if not pisa_status.err:
            pdf.seek(0)
            return pdf.getvalue()
    except Exception as exc:
        logger.warning('xhtml2pdf failed: %s', exc)

    # Try pdfkit
    try:
        import pdfkit
        pdf_bytes = pdfkit.from_string(html_string, False)
        return pdf_bytes
    except Exception as exc:
        logger.warning('pdfkit failed: %s', exc)

    # Try WeasyPrint
    try:
        from weasyprint import HTML
        return HTML(string=html_string, base_url=base_url).write_pdf()
    except Exception as exc:
        logger.warning('weasyprint failed: %s', exc)

    return _simple_pdf([
        f'Certificat de stage: {certificate.certificate_number}',
        f'Stagiaire: {certificate.intern.full_name}',
        f'Stage: {certificate.intern.internship.title}',
        f'Departement: {certificate.intern.internship.department.name}',
        f'Emis le: {certificate.issue_date:%d/%m/%Y}',
        f'UUID: {certificate.uuid}',
    ])


def render_certificate_png(certificate):
    try:
        from . import certificate_render
        return certificate_render.render_png_bytes(certificate)
    except Exception as exc:
        logger.warning('Rendu PNG Cairo indisponible (%s), utilisation du fallback PIL.', exc)
        try:
            from PIL import Image, ImageDraw
        except ImportError:
            raise RuntimeError('La prévisualisation nécessite Cairo ou Pillow.') from exc

        image = Image.new('RGB', (1600, 1100), '#f7f8fb')
        draw = ImageDraw.Draw(image)
        draw.rectangle((35, 35, 1565, 1065), fill='white', outline='#c9972b', width=5)
        draw.rectangle((58, 58, 1542, 1042), outline='#d9b866', width=2)
        draw.rectangle((58, 58, 1542, 65), fill='#172033')
        draw.text((800, 170), 'CERTIFICAT DE STAGE', anchor='mm', fill='#172033')
        draw.text((800, 235), 'Code Growth Alive', anchor='mm', fill='#c9972b')
        draw.text((800, 360), certificate.intern.full_name, anchor='mm', fill='#172033')
        draw.line((360, 390, 1240, 390), fill='#c9972b', width=2)
        draw.text((800, 490), f'Stage : {certificate.intern.internship.title}', anchor='mm', fill='#3c4658')
        draw.text((800, 550), f'Du {certificate.intern.start_date:%d/%m/%Y} au {certificate.intern.end_date:%d/%m/%Y}', anchor='mm', fill='#3c4658')
        draw.text((800, 700), f'Certificat : {certificate.certificate_number}', anchor='mm', fill='#657187')
        draw.text((800, 750), f'Emis le : {certificate.issue_date:%d/%m/%Y}', anchor='mm', fill='#657187')
        draw.text((800, 930), 'Direction — Code Growth Alive', anchor='mm', fill='#172033')
        output = BytesIO()
        image.save(output, format='PNG')
        return output.getvalue()


def attach_certificate_pdf(certificate, request=None):
    pdf_bytes = render_certificate_pdf(certificate, request=request)
    filename = f'{certificate.certificate_number}.pdf'
    certificate.pdf.save(filename, ContentFile(pdf_bytes), save=True)
    return certificate.pdf
