import logging
from io import BytesIO
from django.http import HttpResponse
from django.template.loader import render_to_string
from django.conf import settings

logger = logging.getLogger(__name__)


class WebPDFGenerator:
    """
    Web-based PDF generation with fallbacks to avoid WeasyPrint system dependencies
    """

    @staticmethod
    def generate_pdf(html_string, base_url=None, filename='document.pdf', request=None):
        """
        Generate PDF with multiple fallback strategies
        1. Try xhtml2pdf
        2. Try pdfkit if wkhtmltopdf available
        3. Return HTML for browser printing (web version)
        """
        if base_url is None and request is not None:
            base_url = request.build_absolute_uri('/')
        elif base_url is None:
            base_url = getattr(settings, 'BASE_DIR', '/')

        # Try xhtml2pdf first (pure Python, no system deps)
        try:
            from xhtml2pdf import pisa
            pdf = BytesIO()
            pisa_status = pisa.CreatePDF(html_string, dest=pdf, encoding='utf-8')
            if not pisa_status.err:
                pdf.seek(0)
                response = HttpResponse(pdf.getvalue(), content_type='application/pdf')
                response['Content-Disposition'] = f'attachment; filename="{filename}"'
                return response
        except Exception as e:
            logger.warning(f"xhtml2pdf failed: {e}")

        # Try pdfkit
        try:
            import pdfkit
            options = {
                'page-size': 'A4',
                'margin-top': '0.75in',
                'margin-right': '0.75in',
                'margin-bottom': '0.75in',
                'margin-left': '0.75in',
                'encoding': "UTF-8",
                'no-outline': None
            }
            pdf_bytes = pdfkit.from_string(html_string, False, options=options)
            response = HttpResponse(pdf_bytes, content_type='application/pdf')
            response['Content-Disposition'] = f'attachment; filename="{filename}"'
            return response
        except Exception as e:
            logger.warning(f"pdfkit failed: {e}")

        # Try WeasyPrint as last resort
        try:
            from weasyprint import HTML
            html = HTML(string=html_string, base_url=str(base_url))
            pdf_bytes = html.write_pdf()
            response = HttpResponse(pdf_bytes, content_type='application/pdf')
            response['Content-Disposition'] = f'attachment; filename="{filename}"'
            return response
        except Exception as e:
            logger.warning(f"WeasyPrint failed: {e}")

        # Fallback: Return HTML for browser-based printing (web version)
        response = HttpResponse(html_string, content_type='text/html; charset=utf-8')
        response['Content-Disposition'] = f'inline; filename="{filename}.html"'
        # Add print script
        print_script = '''
        <script>
            window.onload = function() {
                setTimeout(function() {
                    window.print();
                }, 500);
            }
        </script>
        '''
        if '</body>' in html_string:
            html_string = html_string.replace('</body>', print_script + '</body>')
        else:
            html_string += print_script
        response.content = html_string.encode('utf-8')
        return response

    @staticmethod
    def render_from_template(template_name, context, filename='document.pdf', request=None):
        html_string = render_to_string(template_name, context)
        return WebPDFGenerator.generate_pdf(html_string, filename=filename, request=request)


def generate_pdf_response(html_string, filename='document.pdf', request=None):
    return WebPDFGenerator.generate_pdf(html_string, filename=filename, request=request)
