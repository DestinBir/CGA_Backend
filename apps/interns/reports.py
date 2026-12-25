from django.db.models import Avg, Count, F, Q
from django.db.models.functions import TruncMonth

from apps.reporting.definitions import Chart, Result, Table, report
from apps.internships.models import Intern

from .models import attendance_rate


@report('internship-results', 'Résultats des stages', 'internships', icon='fa-graduation-cap', description='Effectifs, assiduité, évaluations et achèvement.')
def results(start, end, params):
    interns = Intern.objects.filter(start_date__lte=end, end_date__gte=start).select_related('internship__department', 'mentor__user').annotate(
        score=Avg((F('evaluations__technical_score') + F('evaluations__communication_score') + F('evaluations__autonomy_score')) / 3.0),
        done=Count('tasks', filter=Q(tasks__status='done'), distinct=True), total=Count('tasks', distinct=True))
    labels = dict(Intern.STATUS_CHOICES)
    counts = {k: 0 for k in labels}
    rows, departments = [], {}
    for i in interns:
        counts[i.status] += 1
        name = i.internship.department.name
        departments[name] = departments.get(name, 0) + 1
        rows.append([i.full_name, i.internship.title, name, i.get_status_display(), attendance_rate(i), f'{i.done} / {i.total}', round(i.score) if i.score is not None else None])
    starts = Intern.objects.filter(start_date__range=(start, end)).annotate(m=TruncMonth('start_date')).values('m').annotate(n=Count('pk')).order_by('m')
    scored = [r[6] for r in rows if r[6] is not None]
    return Result(
        figures=[('Stagiaires', len(rows), 'sur la période'), *[(labels[k], v, '') for k, v in counts.items() if v],
                 ('Note moyenne', round(sum(scored) / len(scored)) if scored else None, 'sur 100')],
        charts=[Chart('Stagiaires par département', list(departments), [('Stagiaires', list(departments.values()))]),
                Chart('Débuts de stage', [s['m'].strftime('%m/%Y') for s in starts], [('Stagiaires', [s['n'] for s in starts])])],
        tables=[Table('Stagiaires', ['Nom', 'Stage', 'Département', 'Statut', 'Assiduité (%)', 'Travaux terminés', 'Note / 100'], rows)])
