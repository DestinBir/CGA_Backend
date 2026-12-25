from django.db.models import Count, Min

from apps.reporting.definitions import Chart, Result, Table, report

from .models import Candidacy, Interview, JobOffer, Stage, StageHistory

FUNNEL = (Stage.SUBMITTED, Stage.REVIEW, Stage.SHORTLISTED, Stage.INTERVIEWED, Stage.SELECTED, Stage.OFFER_SENT, Stage.ACCEPTED)


@report('recruitment-funnel', 'Entonnoir de recrutement', 'recruitment', icon='fa-filter', description='Candidatures reçues sur la période et étape atteinte.')
def funnel(start, end, params):
    items = list(Candidacy.objects.filter(application__created_at__date__range=(start, end)).select_related('application', 'listing'))
    reached = {c.pk: {Stage.SUBMITTED.value, c.stage} for c in items}
    for pk, stage in StageHistory.objects.filter(candidacy__in=reached).values_list('candidacy', 'to_stage'):
        reached[pk].add(stage)
    order = [s.value for s in FUNNEL]
    # Someone interviewed was necessarily examined, even if that step was skipped in the tool.
    furthest = [max((order.index(s) for s in stages if s in order), default=0) for stages in reached.values()]
    counts = [sum(f >= i for f in furthest) for i in range(len(order))]
    accepted = StageHistory.objects.filter(candidacy__in=reached, to_stage=Stage.ACCEPTED).values('candidacy').annotate(on=Min('created_at')).values_list('candidacy', 'on')
    received = {c.pk: c.application.created_at for c in items}
    delays = [(on - received[pk]).days for pk, on in accepted]
    listings = {}
    for c in items:
        row = listings.setdefault(str(c.listing or 'Candidature spontanée ou stage'), [0, 0, 0, 0])
        row[0] += 1
        row[1] += c.is_open
        row[2] += c.stage == Stage.ACCEPTED
        row[3] += c.stage == Stage.REJECTED
    interviews = Interview.objects.filter(scheduled_at__date__range=(start, end)).exclude(status='cancelled').count()
    return Result(
        figures=[('Candidatures', len(items), 'reçues sur la période'), ('Entretiens', interviews, ''), ('Embauches', counts[-1], ''),
                 ("Délai d'embauche (jours)", round(sum(delays) / len(delays)) if delays else None, 'de la réception à l’acceptation')],
        charts=[Chart('Candidats ayant atteint chaque étape', [str(s.label) for s in FUNNEL], [('Candidats', counts)], kind='hbar')],
        tables=[Table('Par offre', ['Offre', 'Reçues', 'En cours', 'Embauches', 'Rejetées'], [[k, *v] for k, v in sorted(listings.items(), key=lambda x: -x[1][0])])])


@report('job-offers', "Offres d'embauche", 'recruitment', icon='fa-envelope-open-text', description='Offres émises et réponses obtenues.')
def offers(start, end, params):
    items = JobOffer.objects.filter(created_at__date__range=(start, end))
    labels = dict(JobOffer.STATUS)
    counts = dict(items.values_list('status').annotate(n=Count('pk')))
    answered = counts.get('accepted', 0) + counts.get('rejected', 0)
    return Result(
        figures=[('Offres', items.count(), ''), ("Taux d'acceptation (%)", round(counts.get('accepted', 0) * 100 / answered) if answered else 0, 'sur les offres ayant reçu une réponse')],
        charts=[Chart('Offres par statut', list(labels.values()), [('Offres', [counts.get(k, 0) for k in labels])])],
        # The salary is absent on purpose: it needs its own permission, not the report's.
        tables=[Table('Offres', ['Candidat', 'Poste', 'Statut', 'Prise de fonction', "Valable jusqu'au"],
                      [[str(o.candidacy), str(o.position), labels[o.status], o.start_date, o.expires_on] for o in items.select_related('candidacy__application', 'position')])])
