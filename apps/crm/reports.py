from decimal import Decimal

from apps.accounting.services import to_base
from apps.reporting.definitions import Chart, Result, Table, report

from .models import Lead, Opportunity


def _usd(amount, item, on):
    try:
        return to_base(amount, item.currency, on)
    except Exception:
        return Decimal('0')


@report('sales-pipeline', 'Pipeline commercial', 'crm', icon='fa-filter-circle-dollar', dated='on', description='Opportunités ouvertes par étape.')
def pipeline(start, end, params):
    stages = [(k, v) for k, v in Opportunity.STAGES if k not in ('won', 'lost')]
    data = {k: [0, Decimal(0), Decimal(0)] for k, _ in stages}
    rows = []
    for o in Opportunity.objects.filter(stage__in=data).select_related('client', 'organization', 'lead', 'owner'):
        row = data[o.stage]
        amount, weighted = _usd(o.amount, o, end), _usd(o.weighted, o, end)
        row[0], row[1], row[2] = row[0] + 1, row[1] + amount, row[2] + weighted
        rows.append([o.title, str(o.party), o.get_stage_display(), amount, weighted, o.expected_close, str(o.owner or '—')])
    return Result(
        figures=[('Opportunités ouvertes', len(rows), ''), ('Valeur totale', sum((d[1] for d in data.values()), Decimal(0)), 'USD'),
                 ('Valeur pondérée', sum((d[2] for d in data.values()), Decimal(0)), 'USD')],
        charts=[Chart('Valeur par étape', [v for _, v in stages], [('Totale', [data[k][1] for k, _ in stages]), ('Pondérée', [data[k][2] for k, _ in stages])], unit='USD')],
        tables=[Table('Opportunités', ['Opportunité', 'Interlocuteur', 'Étape', 'Montant', 'Pondéré', 'Signature prévue', 'Responsable'], rows)])


@report('lead-conversion', 'Conversion des prospects', 'crm', icon='fa-arrows-turn-to-dots', description='Origine des prospects et taux de conversion.')
def conversion(start, end, params):
    leads = Lead.objects.filter(created_at__date__range=(start, end)).select_related('opportunity')
    sources = {}
    for lead in leads:
        row = sources.setdefault(lead.get_source_display(), [0, 0, 0])
        row[0] += 1
        row[1] += lead.status == 'converted'
        row[2] += getattr(getattr(lead, 'opportunity', None), 'stage', '') == 'won'
    closed = Opportunity.objects.filter(closed_on__range=(start, end))
    won, lost = closed.filter(stage='won'), closed.filter(stage='lost')
    total, converted = sum(r[0] for r in sources.values()), sum(r[1] for r in sources.values())
    decided = won.count() + lost.count()
    return Result(
        figures=[('Prospects', total, ''), ('Taux de conversion (%)', round(converted * 100 / total) if total else 0, ''),
                 ('Taux de réussite (%)', round(won.count() * 100 / decided) if decided else 0, 'opportunités conclues'),
                 ('Ventes gagnées', sum((_usd(o.amount, o, o.closed_on) for o in won), Decimal(0)), 'USD')],
        charts=[Chart('Prospects par origine', list(sources), [('Reçus', [r[0] for r in sources.values()]), ('Convertis', [r[1] for r in sources.values()])])],
        tables=[Table('Origines', ['Origine', 'Prospects', 'Convertis', 'Ventes', 'Conversion (%)'], [[k, *r, round(r[1] * 100 / r[0])] for k, r in sources.items()]),
                Table('Motifs de perte', ['Opportunité', 'Motif', 'Date'], [[o.title, o.lost_reason, o.closed_on] for o in lost])])
