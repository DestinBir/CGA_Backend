"""Report registry. A report is one function ``build(start, end, params)`` that
returns a ``Result``; page, charts, exports and permissions are shared."""
from dataclasses import dataclass, field
from typing import Callable

DOMAINS = {
    'finance': 'Finances', 'hr': 'Ressources humaines', 'recruitment': 'Recrutement', 'projects': 'Projets',
    'products': 'Produits', 'subscriptions': 'Abonnements', 'internships': 'Stages', 'training': 'Formations',
    'crm': 'Relation client', 'communications': 'Communication', 'company': "Vue d'ensemble",
}


@dataclass
class Table:
    title: str
    headers: list
    rows: list
    total: list | None = None
    note: str = ''


@dataclass
class Chart:
    title: str
    labels: list
    series: list            # [(name, [values])]
    kind: str = 'bar'       # bar, line or hbar
    unit: str = ''


@dataclass
class Result:
    figures: list = field(default_factory=list)   # (label, value, hint)
    charts: list = field(default_factory=list)
    tables: list = field(default_factory=list)
    warnings: list = field(default_factory=list)
    notes: list = field(default_factory=list)


@dataclass
class Report:
    slug: str
    title: str
    domain: str
    build: Callable
    description: str = ''
    icon: str = 'fa-chart-column'
    params: Callable | None = None      # () -> {name: forms.Field}
    dated: str = 'range'                # range, or "on" for a position at the end date

    @property
    def view_code(self):
        return f'reporting.view_{self.domain}'

    @property
    def export_code(self):
        return f'reporting.export_{self.domain}'


REPORTS: dict[str, Report] = {}


def report(slug, title, domain, **options):
    if domain not in DOMAINS:
        raise ValueError(domain)

    def register(build):
        REPORTS[slug] = Report(slug, title, domain, build, **options)
        return build
    return register
