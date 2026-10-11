from django.core.files.base import ContentFile
from django.template.loader import render_to_string

import logging

from core.utils.pdf import html_to_pdf, simple_pdf

logger = logging.getLogger(__name__)


def render_certificate_pdf(certificate, request=None):
    try:
        from . import certificate_render
        return certificate_render.render_pdf_bytes(certificate)
    except Exception as exc:
        logger.warning('Rendu cairo du certificat impossible (%s), fallback HTML/PDF.', exc)

    base_url = None
    if request:
        base_url = request.build_absolute_uri('/')
    html = render_to_string('internships/certificate_pdf.html', {'certificate': certificate})

    try:
        return html_to_pdf(
            html,
            base_url=base_url,
            title=f'Certificat {certificate.certificate_number}',
        )
    except Exception as exc:
        logger.warning('Génération PDF du certificat impossible (%s), fallback texte.', exc)
        return simple_pdf([
            f'Certificat de stage: {certificate.certificate_number}',
            f'Stagiaire: {certificate.intern.full_name}',
            f'Stage: {certificate.intern.internship.title}',
            f'Departement: {certificate.intern.internship.department.name}',
            f'Emis le: {certificate.issue_date:%d/%m/%Y}',
            f'UUID: {certificate.uuid}',
        ], title='Certificat')


def render_certificate_png(certificate):
    from . import certificate_render
    return certificate_render.render_png_bytes(certificate)


def attach_certificate_pdf(certificate, request=None):
    pdf_bytes = render_certificate_pdf(certificate, request=request)
    filename = f'{certificate.certificate_number}.pdf'
    certificate.pdf.save(filename, ContentFile(pdf_bytes), save=True)
    return certificate.pdf
