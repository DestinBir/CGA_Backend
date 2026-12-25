from datetime import date
from io import BytesIO
from types import SimpleNamespace
from uuid import UUID

from django.template.loader import render_to_string
from django.test import SimpleTestCase
from pypdf import PdfReader
from weasyprint import HTML
from xhtml2pdf import pisa
from apps.internships.pdf import _simple_pdf, render_certificate_pdf


class CertificatePDFDesignTests(SimpleTestCase):
    def certificate(self):
        internship = SimpleNamespace(title='Développement logiciel', department=SimpleNamespace(name='CODEGA'))
        intern = SimpleNamespace(
            full_name='Marie Exemple', internship=internship,
            start_date=date(2026, 1, 5), end_date=date(2026, 4, 5),
        )
        return SimpleNamespace(
            intern=intern, certificate_number='CGA-INT-2026-001', issue_date=date(2026, 4, 6),
            authorized_signature='Direction CGA', uuid=UUID('12345678-1234-5678-1234-567812345678'),
            get_verify_url=lambda: '/certificate/verify/12345678-1234-5678-1234-567812345678/',
        )

    def test_html_certificate_renders_on_one_landscape_page(self):
        certificate = self.certificate()
        html = render_to_string('internships/certificate_pdf.html', {'certificate': certificate})
        output = BytesIO()
        self.assertFalse(pisa.CreatePDF(html, dest=output, encoding='utf-8').err)
        for engine, pdf in (('weasyprint', HTML(string=html).write_pdf()), ('xhtml2pdf', output.getvalue())):
            with self.subTest(engine=engine):
                pages = PdfReader(BytesIO(pdf)).pages
                self.assertEqual(len(pages), 1)
                self.assertGreater(float(pages[0].mediabox.width), float(pages[0].mediabox.height))
                text = pages[0].extract_text()
                for expected in ('Marie Exemple', 'Développement logiciel', 'CGA-INT-2026-001',
                                 'CODEGA', '06/04/2026', '12345678-1234-5678-1234-567812345678'):
                    self.assertIn(expected, text)

    def test_actual_pdf_contains_certificate_details(self):
        certificate = self.certificate()
        pdf = render_certificate_pdf(certificate)
        pages = PdfReader(BytesIO(pdf)).pages
        self.assertEqual(len(pages), 1)
        text = pages[0].extract_text()
        for expected in ('Marie Exemple', 'Développement logiciel', 'CGA-INT-2026-001', '05/01/2026', '05/04/2026'):
            self.assertIn(expected, text)

    def test_basic_fallback_starts_inside_landscape_page(self):
        pdf = _simple_pdf(['Stagiaire: Marie Exemple', 'Période: 05/01/2026'])
        page = PdfReader(BytesIO(pdf)).pages[0]
        self.assertIn('Marie Exemple', page.extract_text())
        self.assertIn(b'50 545 Td', page.get_contents().get_data())
