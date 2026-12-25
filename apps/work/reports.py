from django.db.models import Count, Q, Sum
from django.utils import timezone

from apps.reporting.definitions import Chart, Result, Table, report
from apps.core.status import ProjectStatus
from apps.projects.models import Project

from .models import ProjectTask, TimeEntry


@report('project-performance', 'Performance des projets', 'projects', icon='fa-gauge-high',
        description='Avancement, retards et budget des projets de la période.')
def performance(start, end, params):
    today = timezone.localdate()
    projects = Project.objects.filter(start_date__lte=end).filter(Q(completion_date__isnull=True) | Q(completion_date__gte=start)
        ).select_related('client', 'project_manager').annotate(
        open_tasks=Count('tasks', filter=~Q(tasks__status='done')),
        late_tasks=Count('tasks', filter=Q(tasks__due_date__lt=today) & ~Q(tasks__status='done')))
    rows = [[p.name, p.client.name, str(p.project_manager or '—'), p.get_status_display(), p.progress_percent, p.open_tasks,
             p.late_tasks, p.deadline, 'Oui' if p.is_overdue else 'Non'] for p in projects]
    labels = dict(ProjectStatus.choices)
    counts = {}
    for p in projects:
        counts[p.status] = counts.get(p.status, 0) + 1
    return Result(
        figures=[('Projets', len(rows), 'sur la période'), ('En retard', sum(r[8] == 'Oui' for r in rows), 'échéance dépassée'),
                 ('Tâches ouvertes', sum(r[5] for r in rows), ''), ('Tâches en retard', sum(r[6] for r in rows), '')],
        charts=[Chart('Projets par statut', [str(labels.get(k, k)) for k in counts], [('Projets', list(counts.values()))])],
        tables=[Table('Projets', ['Projet', 'Client', 'Responsable', 'Statut', 'Avancement (%)', 'Tâches ouvertes',
                                  'Tâches en retard', 'Échéance', 'En retard'], rows)])


@report('time-tracking', 'Temps passé', 'projects', icon='fa-stopwatch', description='Heures par projet et par collaborateur.')
def time_tracking(start, end, params):
    entries = TimeEntry.objects.filter(date__range=(start, end)).exclude(status='rejected')
    by = lambda *f: entries.order_by().values(*f).annotate(total=Sum('hours'), billable=Sum('hours', filter=Q(is_billable=True))).order_by('-total')
    projects, people = list(by('project__name')), list(by('user__first_name', 'user__last_name', 'user__username'))
    total = sum((r['total'] for r in projects), 0)
    billable = sum((r['billable'] or 0 for r in projects), 0)
    return Result(
        figures=[('Heures déclarées', total, 'h'), ('Heures facturables', billable, 'h')],
        charts=[Chart('Heures par projet', [r['project__name'] for r in projects[:12]],
                      [('Heures', [r['total'] for r in projects[:12]])], kind='hbar', unit='h')],
        tables=[Table('Par projet', ['Projet', 'Heures', 'Facturables'], [[r['project__name'], r['total'], r['billable'] or 0] for r in projects]),
                Table('Par collaborateur', ['Collaborateur', 'Heures', 'Facturables'],
                      [[f"{r['user__first_name']} {r['user__last_name']}".strip() or r['user__username'], r['total'], r['billable'] or 0]
                       for r in people])])


@report('workload', 'Charge de travail', 'projects', icon='fa-users-gear', dated='on', description='Tâches ouvertes par personne.')
def workload(start, end, params):
    today = timezone.localdate()
    people = {}
    for task in ProjectTask.objects.exclude(status='done').select_related('assignee'):
        row = people.setdefault(str(task.assignee or 'Non attribuée'), [0, 0, 0])
        row[0] += 1
        row[1] += bool(task.due_date and task.due_date < today)
        row[2] += task.estimated_hours or 0
    rows = sorted(([name, *v] for name, v in people.items()), key=lambda r: -r[1])
    return Result(charts=[Chart('Tâches ouvertes', [r[0] for r in rows], [('Ouvertes', [r[1] for r in rows]), ('En retard', [r[2] for r in rows])], kind='hbar')],
                  tables=[Table('Charge', ['Personne', 'Tâches ouvertes', 'En retard', 'Heures estimées'], rows)])
