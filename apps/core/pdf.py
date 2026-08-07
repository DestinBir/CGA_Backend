from django.http import HttpResponse
from django.template.loader import render_to_string


def render_pdf(request, template_name, context, filename, base_url=None):
    html = render_to_string(template_name, context, request=request)
    try:
        from weasyprint import HTML
    except ImportError:
        return HttpResponse(html)
    response = HttpResponse(content_type='application/pdf')
    response['Content-Disposition'] = f'inline; filename="{filename}"'
    HTML(string=html, base_url=base_url or request.build_absolute_uri('/')).write_pdf(response)
    return response
