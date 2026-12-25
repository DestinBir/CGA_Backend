"""Company-wide view: every line comes from the module reports, so figures agree."""
from datetime import timedelta
from decimal import Decimal

from .definitions import REPORTS, Chart, Result, Table, report

# (section, report)
SECTIONS = (
    ('Finances', 'profit-and-loss'), ('Trésorerie', 'cash-flow'), ('Abonnements', 'subscription-revenue'),
    ('Clients', 'lead-conversion'), ('Projets', 'project-performance'), ('Ressources humaines', 'workforce'),
    ('Recrutement', 'recruitment-funnel'), ('Stages', 'internship-results'), ('Formations', 'training-results'),
)


def previous(start, end):
    """The period of the same length just before."""
    length = end - start
    return start - length - timedelta(days=1), start - timedelta(days=1)


@report('company-performance', "Performance de l'entreprise", 'company', icon='fa-building',
        description='Indicateurs clés de chaque activité, comparés à la période précédente.')
def performance(start, end, params):
    from apps.accounting.statements import monthly_result
    before = previous(start, end)
    rows, warnings, headline = [], [], []
    for section, slug in SECTIONS:
        now, then = REPORTS[slug].build(start, end, {}), REPORTS[slug].build(*before, {})
        warnings += now.warnings
        past = {f[0]: f[1] for f in then.figures}
        for label, value, hint in now.figures:
            old = past.get(label)
            change = None
            if isinstance(value, (int, float, Decimal)) and isinstance(old, (int, float, Decimal)) and old:
                change = round(Decimal(value - old) * 100 / abs(Decimal(old)), 1)
            rows.append([section, label, value, old, change])
        headline += [(f'{section} : {f[0].lower()}', f[1], f[2]) for f in now.figures[:1]]
    months = monthly_result(start, end)
    return Result(
        figures=headline, warnings=list(dict.fromkeys(warnings)),
        charts=[Chart('Produits et charges', [f'{m:%m/%y}' for m in months], [('Produits', [r['income'] for r in months.values()]), ('Charges', [r['expense'] for r in months.values()])], unit='USD')],
        tables=[Table('Indicateurs', ['Activité', 'Indicateur', 'Période', 'Période précédente', 'Évolution (%)'], rows)],
        notes=[f'Période précédente : du {before[0]:%d/%m/%Y} au {before[1]:%d/%m/%Y}.',
               'Ce rapport réunit des chiffres de tous les modules : ne donnez son accès qu’à la direction.'])
