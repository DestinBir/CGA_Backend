"""CSV, Excel and PDF output shared by lists and reports."""
import csv
import datetime
import io
from decimal import Decimal

from django.http import HttpResponse
from django.utils import timezone
from django.utils.text import slugify

FORMATS = ('csv', 'xlsx', 'pdf')
XLSX = 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'


def neutralise(value):
    """Stop spreadsheet apps from executing user-supplied text as a formula."""
    if isinstance(value, str) and value[:1] in ('=', '+', '-', '@', '\t', '\r'):
        return "'" + value
    return value


def _csv(title, headers, rows):
    buffer = io.StringIO()
    writer = csv.writer(buffer, delimiter=';')
    writer.writerow([neutralise(h) for h in headers])
    writer.writerows([neutralise(v) for v in row] for row in rows)
    return ('\ufeff' + buffer.getvalue()).encode('utf-8'), 'text/csv; charset=utf-8'


def _xlsx(title, headers, rows):
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill
    from openpyxl.utils import get_column_letter

    book = Workbook()
    sheet = book.active
    sheet.title = ''.join(c for c in title if c not in '[]:*?/\\')[:31] or 'Export'
    sheet.append([neutralise(h) for h in headers])
    for cell in sheet[1]:
        cell.font = Font(bold=True, color='FFFFFF')
        cell.fill = PatternFill('solid', fgColor='0F172A')
    widths = [len(str(h)) for h in headers]
    for row in rows:
        values = [neutralise(v) for v in row]
        sheet.append(values)
        widths = [max(w, len(str(v))) for w, v in zip(widths, values)]
    for index, width in enumerate(widths, 1):
        sheet.column_dimensions[get_column_letter(index)].width = min(width + 2, 60)
    sheet.freeze_panes = 'A2'
    buffer = io.BytesIO()
    book.save(buffer)
    return buffer.getvalue(), XLSX


def _text(value):
    if isinstance(value, Decimal):
        return f'{value:,.2f}'.replace(',', ' ')
    if isinstance(value, datetime.date):
        return value.strftime('%d/%m/%Y')
    return '' if value is None else str(value)


def _pdf(title, headers, rows):
    from xml.sax.saxutils import escape

    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4, landscape
    from reportlab.lib.styles import getSampleStyleSheet
    from reportlab.lib.units import mm
    from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

    styles = getSampleStyleSheet()
    body = styles['BodyText'].clone('cell', fontSize=7.5, leading=9.5)
    head = styles['BodyText'].clone('head', fontSize=7.5, leading=9.5, textColor=colors.white,
                                    fontName='Helvetica-Bold')
    buffer = io.BytesIO()
    document = SimpleDocTemplate(buffer, pagesize=landscape(A4), title=title, author='CGA Enterprise',
                                 leftMargin=12 * mm, rightMargin=12 * mm, topMargin=12 * mm, bottomMargin=12 * mm)
    data = [[Paragraph(escape(str(h)), head) for h in headers]]
    data += [[Paragraph(escape(_text(v)), body) for v in row] for row in rows]
    table = Table(data, repeatRows=1, colWidths=[document.width / max(len(headers), 1)] * len(headers))
    table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#0F172A')),
        ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.HexColor('#F8FAFC')]),
        ('LINEBELOW', (0, 0), (-1, -1), 0.25, colors.HexColor('#E2E8F0')),
        ('VALIGN', (0, 0), (-1, -1), 'TOP'),
    ]))
    stamp = timezone.localtime().strftime('%d/%m/%Y %H:%M')
    document.build([Paragraph(escape(title), styles['Title']),
                    Paragraph(f'Code, Growth Alive — édité le {stamp}', styles['BodyText']),
                    Spacer(1, 5 * mm), table])
    return buffer.getvalue(), 'application/pdf'


def export_response(fmt, title, headers, rows):
    content, content_type = {'csv': _csv, 'xlsx': _xlsx, 'pdf': _pdf}[fmt](title, headers, list(rows))
    response = HttpResponse(content, content_type=content_type)
    stamp = timezone.localdate().isoformat()
    response['Content-Disposition'] = f'attachment; filename="{slugify(title) or "export"}-{stamp}.{fmt}"'
    response['X-Content-Type-Options'] = 'nosniff'
    return response
