from itertools import groupby

from django.contrib.auth.decorators import login_required
from django.http import Http404
from django.shortcuts import render

from apps.access import audit
from apps.access.services import authorize, can
from apps.erp.exporting import FORMATS, export_response

from .definitions import DOMAINS, REPORTS
from .periods import resolve


def _report(request, slug, export=False):
    report = REPORTS.get(slug)
    if report is None:
        raise Http404
    authorize(request.user, report.view_code)
    if export:
        authorize(request.user, report.export_code)
    start, end, form = resolve(request.GET, extra=report.params() if report.params else None)
    result = report.build(start, end, getattr(form, 'cleaned_data', {}))
    return report, start, end, form, result


@login_required
def index(request):
    allowed = [r for r in REPORTS.values() if can(request.user, r.view_code)]
    order = list(DOMAINS)
    allowed.sort(key=lambda r: (order.index(r.domain), r.title))
    groups = [(DOMAINS[domain], list(items)) for domain, items in groupby(allowed, key=lambda r: r.domain)]
    return render(request, 'erp/reporting/index.html', {'page_title': 'Rapports', 'groups': groups})


@login_required
def detail(request, slug):
    report, start, end, form, result = _report(request, slug)
    charts = [{'title': c.title, 'labels': [str(l) for l in c.labels], 'kind': c.kind, 'unit': c.unit,
               'series': [{'name': name, 'values': [float(v or 0) for v in values]} for name, values in c.series]}
              for c in result.charts if any(any(values) for _, values in c.series)]
    return render(request, 'erp/reporting/detail.html', {
        'page_title': report.title, 'report': report, 'start': start, 'end': end, 'form': form, 'result': result,
        'charts': charts, 'domain': DOMAINS[report.domain], 'query': request.GET.urlencode(),
        'formats': FORMATS if can(request.user, report.export_code) else ()})


@login_required
def export(request, slug, fmt):
    if fmt not in FORMATS:
        raise Http404
    report, start, end, _form, result = _report(request, slug, export=True)
    index = request.GET.get('table', '')
    tables = result.tables
    if index.isdigit() and int(index) < len(tables):
        tables = [tables[int(index)]]
    width = max((len(t.headers) for t in tables), default=2)
    pad = lambda row: list(row) + [''] * (width - len(row))
    if len(tables) == 1:
        headers, rows = tables[0].headers, [list(r) for r in tables[0].rows]
        if tables[0].total:
            rows.append(list(tables[0].total))
    else:
        headers, rows = pad(['Section']), []
        for table in tables:
            rows += [pad([table.title]), pad(table.headers), *(pad(r) for r in table.rows)]
            if table.total:
                rows.append(pad(table.total))
            rows.append(pad(['']))
    if not tables:
        headers, rows = ['Indicateur', 'Valeur'], [[f[0], f[1]] for f in result.figures]
    audit.record('export', user=request.user, module='reporting', changes={'report': slug, 'format': fmt})
    period = f'au {end:%d-%m-%Y}' if report.dated == 'on' else f'{start:%d-%m-%Y} au {end:%d-%m-%Y}'
    return export_response(fmt, f'{report.title} {period}', headers, rows)
