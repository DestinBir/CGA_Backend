from io import BytesIO

import logging

from django.core.files.base import ContentFile
from django.template.loader import render_to_string
from django.conf import settings

logger = logging.getLogger(__name__)


def _escape_pdf_text(value):
    return str(value).replace('\\', '\\\\').replace('(', '\\(').replace(')', '\\)')


def _simple_pdf(lines, title='Certificat'):
    content_lines = ['BT', '/F1 18 Tf', '18 TL', '50 545 Td', f'({_escape_pdf_text(title)}) Tj', '/F1 12 Tf']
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
    verify_url = settings.SITE_URL.rstrip('/') + certificate.get_verify_url()
    html_string = render_to_string('internships/certificate_pdf.html', {
        'certificate': certificate, 'verify_url': verify_url,
    })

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
        f'Du {certificate.intern.start_date:%d/%m/%Y} au {certificate.intern.end_date:%d/%m/%Y}',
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
            from PIL import Image, ImageDraw, ImageFont
        except ImportError:
            raise RuntimeError('La prévisualisation nécessite Cairo ou Pillow.') from exc

        image = Image.new('RGB', (1600, 1100), '#f2f6f5')
        draw = ImageDraw.Draw(image)
        draw.rectangle((34, 34, 1566, 1066), fill='white', outline='#d7e1df', width=2)
        draw.rectangle((34, 34, 1566, 62), fill='#075052')
        draw.rectangle((34, 62, 1566, 70), fill='#d6aa48')

        font_paths = {
            'regular': '/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',
            'bold': '/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf',
            'serif': '/usr/share/fonts/truetype/dejavu/DejaVuSerif.ttf',
            'serif_bold': '/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf',
        }

        def font(style, size):
            try:
                return ImageFont.truetype(font_paths[style], size)
            except OSError:
                return ImageFont.load_default()

        def centered_text(text, y, selected_font, color, max_width=1400, spacing=8):
            words = str(text).split()
            lines = []
            line = ''
            for word in words:
                candidate = f'{line} {word}'.strip()
                if draw.textbbox((0, 0), candidate, font=selected_font)[2] <= max_width:
                    line = candidate
                else:
                    if line:
                        lines.append(line)
                    line = word
            if line:
                lines.append(line)
            for index, value in enumerate(lines):
                bounds = draw.textbbox((0, 0), value, font=selected_font)
                width = bounds[2] - bounds[0]
                draw.text(((1600 - width) / 2, y + index * spacing), value, font=selected_font, fill=color)
            return y + len(lines) * spacing

        teal = '#075052'
        muted = '#667a79'
        gold = '#d6aa48'
        draw.text((100, 112), 'CODE, GROWTH ALIVE', font=font('bold', 25), fill=teal)
        draw.text((100, 150), 'BUKAVU · RÉPUBLIQUE DÉMOCRATIQUE DU CONGO', font=font('regular', 13), fill=muted)

        draw.rounded_rectangle((1190, 105, 1510, 190), radius=16, fill='#f1f6f5')
        draw.text((1350, 125), 'CERTIFICAT OFFICIEL', font=font('bold', 13), fill=muted, anchor='mm')
        draw.text((1350, 160), certificate.certificate_number, font=font('bold', 19), fill=teal, anchor='mm')

        draw.text((800, 255), 'CERTIFICAT', font=font('serif_bold', 49), fill=teal, anchor='mm')
        draw.text((800, 312), 'DE STAGE', font=font('bold', 20), fill='#458080', anchor='mm')
        draw.line((710, 350, 890, 350), fill=gold, width=4)
        draw.text((800, 390), 'CE CERTIFICAT EST DÉCERNÉ À', font=font('bold', 15), fill=muted, anchor='mm')
        centered_text(certificate.intern.full_name, 420, font('serif_bold', 40), '#1b6869', max_width=1400, spacing=48)
        draw.text((800, 485), 'POUR LA RÉUSSITE DE SON PARCOURS PROFESSIONNEL', font=font('regular', 14), fill=muted, anchor='mm')

        draw.rounded_rectangle((160, 525, 1440, 590), radius=15, fill=teal)
        centered_text(certificate.intern.internship.title, 546, font('bold', 22), 'white', max_width=1200, spacing=26)
        centered_text(
            f"Stage réalisé au département {certificate.intern.internship.department.name} au sein de Code Growth Alive.",
            615, font('regular', 16), '#46595a', max_width=1300, spacing=24,
        )

        panel = (95, 690, 1505, 835)
        draw.rounded_rectangle(panel, radius=18, fill='#f3f6f5')
        details = (
            ('PÉRIODE DU STAGE', f'{certificate.intern.start_date:%d/%m/%Y} — {certificate.intern.end_date:%d/%m/%Y}'),
            ("DATE D'ÉMISSION", f'{certificate.issue_date:%d/%m/%Y}'),
            ('DÉPARTEMENT', certificate.intern.internship.department.name),
        )
        column_width = (panel[2] - panel[0]) // 3
        for index, (label, value) in enumerate(details):
            left = panel[0] + index * column_width
            if index:
                draw.line((left, 715, left, 810), fill='#d7e1df', width=2)
            draw.text((left + column_width // 2, 730), label, font=font('bold', 13), fill=muted, anchor='mm')
            draw.text((left + column_width // 2, 775), value, font=font('bold', 17), fill=teal, anchor='mm')

        if certificate.authorized_signature:
            draw.text((110, 900), certificate.authorized_signature, font=font('serif', 24), fill=teal)
        draw.line((110, 940, 580, 940), fill='#aab9b7', width=2)
        draw.text((110, 960), 'SIGNATURE AUTORISÉE · DIRECTION', font=font('bold', 12), fill=muted)

        draw.rounded_rectangle((1070, 885, 1495, 1015), radius=16, fill='#f7f9f8', outline='#d7e1df', width=2)
        draw.text((1282, 915), 'RÉFÉRENCE DE VÉRIFICATION', font=font('bold', 12), fill=muted, anchor='mm')
        draw.text((1282, 958), str(certificate.uuid), font=font('regular', 13), fill=teal, anchor='mm')
        draw.text((800, 1020), certificate.certificate_number, font=font('regular', 13), fill=muted, anchor='mm')

        output = BytesIO()
        image.save(output, format='PNG')
        return output.getvalue()


def attach_certificate_pdf(certificate, request=None):
    pdf_bytes = render_certificate_pdf(certificate, request=request)
    filename = f'{certificate.certificate_number}.pdf'
    certificate.pdf.save(filename, ContentFile(pdf_bytes), save=True)
    return certificate.pdf
