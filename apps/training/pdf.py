import io

from django.conf import settings
from django.urls import reverse


def verification_url(certificate):
    return settings.SITE_URL + reverse('training:verify_number', args=[certificate.number])


def render(certificate):
    from reportlab.graphics import renderPDF
    from reportlab.graphics.barcode.qr import QrCodeWidget
    from reportlab.graphics.shapes import Drawing
    from reportlab.lib import colors
    from reportlab.lib.enums import TA_CENTER
    from reportlab.lib.pagesizes import A4, landscape
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.lib.units import mm
    from reportlab.pdfgen import canvas
    from reportlab.platypus import Paragraph
    from xml.sax.saxutils import escape

    buffer, (width, height) = io.BytesIO(), landscape(A4)
    page, template = canvas.Canvas(buffer, pagesize=(width, height)), certificate.template
    accent, ink = colors.HexColor(template.accent), colors.HexColor('#0F172A')
    page.setTitle(f'{template.heading} {certificate.number}')
    page.setAuthor('Code, Growth Alive')
    page.setStrokeColor(accent)
    page.setLineWidth(3)
    page.rect(10 * mm, 10 * mm, width - 20 * mm, height - 20 * mm)
    page.setLineWidth(.6)
    page.rect(13 * mm, 13 * mm, width - 26 * mm, height - 26 * mm)

    def centred(text, y, font, size, color=ink):
        page.setFont(font, size)
        page.setFillColor(color)
        while page.stringWidth(text, font, size) > width - 60 * mm and size > 10:
            size -= 1
            page.setFont(font, size)
        page.drawCentredString(width / 2, y, text)
    centred('CODE, GROWTH ALIVE', height - 34 * mm, 'Helvetica-Bold', 13, accent)
    centred(template.heading, height - 56 * mm, 'Times-Bold', 34)
    centred('Ce certificat est décerné à', height - 74 * mm, 'Helvetica', 12, colors.HexColor('#475569'))
    centred(certificate.recipient_name, height - 92 * mm, 'Times-BoldItalic', 28, accent)
    text = Paragraph(escape(certificate.body), ParagraphStyle('body', fontName='Helvetica', fontSize=13, leading=19, alignment=TA_CENTER, textColor=ink))
    _, used = text.wrap(width - 90 * mm, 60 * mm)
    text.drawOn(page, 45 * mm, height - 104 * mm - used)
    page.setFont('Helvetica-Bold', 11)
    page.drawString(30 * mm, 38 * mm, template.signatory_name)
    page.setFont('Helvetica', 9.5)
    page.drawString(30 * mm, 33 * mm, template.signatory_title)
    page.drawString(30 * mm, 24 * mm, f'Délivré le {certificate.issued_on:%d/%m/%Y}   ·   N° {certificate.number}')
    code, size = QrCodeWidget(verification_url(certificate)), 26 * mm
    x0, y0, x1, y1 = code.getBounds()
    drawing = Drawing(size, size, transform=[size / (x1 - x0), 0, 0, size / (y1 - y0), 0, 0])
    drawing.add(code)
    renderPDF.draw(drawing, page, width - 30 * mm - size, 22 * mm)
    if certificate.status == 'revoked':
        page.saveState()
        page.translate(width / 2, height / 2)
        page.rotate(28)
        page.setFont('Helvetica-Bold', 90)
        page.setFillColor(colors.Color(.8, .1, .1, alpha=.25))
        page.drawCentredString(0, 0, 'RÉVOQUÉ')
        page.restoreState()
    page.save()
    return buffer.getvalue()
