from decimal import Decimal

from django.db.models import Count, Q

from apps.reporting.definitions import Chart, Result, Table, report

from .models import Attendance, Employee, EmploymentContract, LeaveRequest, PerformanceReview


@report('workforce', 'Effectifs', 'hr', icon='fa-address-card', description='Effectif, arrivées, départs et contrats qui prennent fin.')
def workforce(start, end, params):
    present = Employee.objects.filter(hired_on__lte=end).filter(Q(left_on=None) | Q(left_on__gt=end))
    joined = Employee.objects.filter(hired_on__range=(start, end)).select_related('department', 'position')
    left = Employee.objects.filter(left_on__range=(start, end)).select_related('department', 'position')
    opening = Employee.objects.filter(hired_on__lt=start).filter(Q(left_on=None) | Q(left_on__gte=start)).count()
    average = (opening + present.count()) / 2
    departments = list(present.values('department__name').annotate(n=Count('pk')).order_by('-n', 'department__name'))
    types = dict(EmploymentContract.TYPES)
    contracts = list(EmploymentContract.objects.filter(status='active').values('contract_type').annotate(n=Count('pk')).order_by('-n'))
    ending = EmploymentContract.objects.filter(status='active', end_date__range=(start, end)).select_related('employee')
    row = lambda e, day: [str(e), str(e.department), str(e.position or '—'), day]
    return Result(
        figures=[('Effectif', present.count(), f'au {end:%d/%m/%Y}'), ('Arrivées', len(joined), ''), ('Départs', len(left), ''),
                 ('Taux de départ (%)', round(len(left) * 100 / average, 1) if average else 0, 'départs / effectif moyen')],
        charts=[Chart('Effectif par département', [d['department__name'] for d in departments], [('Employés', [d['n'] for d in departments])], kind='hbar'),
                Chart('Contrats en vigueur', [types[c['contract_type']] for c in contracts], [('Contrats', [c['n'] for c in contracts])])],
        tables=[Table('Arrivées', ['Employé', 'Département', 'Poste', 'Date'], [row(e, e.hired_on) for e in joined]),
                Table('Départs', ['Employé', 'Département', 'Poste', 'Date'], [row(e, e.left_on) for e in left]),
                Table('Contrats qui prennent fin', ['Employé', 'Type', 'Fin'], [[str(c.employee), c.get_contract_type_display(), c.end_date] for c in ending])])


@report('attendance', 'Présences et congés', 'hr', icon='fa-clock', description='Assiduité et jours de congé approuvés par employé.')
def attendance(start, end, params):
    labels = dict(Attendance.STATUS)
    people = {}
    for item in Attendance.objects.filter(date__range=(start, end)).values('employee', 'status').annotate(n=Count('pk')):
        people.setdefault(item['employee'], {})[item['status']] = item['n']
    leave = {}
    for request in LeaveRequest.objects.filter(status='approved', start_date__lte=end, end_date__gte=start):
        # Count only the days that fall inside the period.
        days = (min(request.end_date, end) - max(request.start_date, start)).days + 1
        leave[request.employee_id] = leave.get(request.employee_id, 0) + days
    employees = Employee.objects.filter(pk__in=set(people) | set(leave)).select_related('department')
    rows = [[str(e), str(e.department), *(people.get(e.pk, {}).get(s, 0) for s in labels), leave.get(e.pk, 0)] for e in employees]
    totals = [sum(p.get(s, 0) for p in people.values()) for s in labels]
    recorded = sum(totals)
    absent = sum(p.get('absent', 0) for p in people.values())
    return Result(
        figures=[('Journées saisies', recorded, ''), ("Taux d'absence (%)", round(absent * 100 / recorded, 1) if recorded else 0, 'absences / journées saisies'),
                 ('Jours de congé', sum(leave.values()), 'jours calendaires approuvés')],
        charts=[Chart('Journées par statut', list(labels.values()), [('Journées', totals)])],
        tables=[Table('Par employé', ['Employé', 'Département', *labels.values(), 'Jours de congé'], rows)])


@report('performance-reviews', 'Évaluations de performance', 'hr', icon='fa-star-half-stroke', description='Moyennes par critère et par employé.')
def reviews(start, end, params):
    items = list(PerformanceReview.objects.exclude(status='draft').filter(period_end__range=(start, end)).select_related('employee__department', 'reviewer'))
    criteria = [('quality', 'Qualité'), ('delivery', 'Délais'), ('teamwork', "Travail d'équipe"), ('initiative', 'Initiative')]
    mean = lambda values: round(Decimal(sum(values)) / len(values), 2) if values else Decimal(0)
    return Result(
        figures=[('Évaluations', len(items), 'transmises ou prises en compte'), ('Moyenne générale', mean([Decimal(str(i.average)) for i in items]), 'sur 5')],
        charts=[Chart('Moyenne par critère (sur 5)', [label for _, label in criteria], [('Moyenne', [mean([getattr(i, f) for i in items]) for f, _ in criteria])])],
        tables=[Table('Évaluations', ['Employé', 'Département', 'Fin de période', *(label for _, label in criteria), 'Moyenne', 'Évaluateur'],
                      [[str(i.employee), str(i.employee.department), i.period_end, *(getattr(i, f) for f, _ in criteria), Decimal(str(i.average)), str(i.reviewer or '—')] for i in items])])
