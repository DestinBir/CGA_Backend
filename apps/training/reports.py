from apps.reporting.definitions import Chart, Result, Table, report

from .models import TrainingCertificate, TrainingCohort


@report('training-results', 'Formations et certifications', 'training', icon='fa-certificate', description='Inscriptions, réussite et certificats par session.')
def results(start, end, params):
    rows = []
    for cohort in TrainingCohort.objects.filter(start_date__lte=end, end_date__gte=start).select_related('program'):
        statuses = list(cohort.enrollments.values_list('status', flat=True))
        done, failed = statuses.count('completed'), statuses.count('failed')
        rows.append([cohort.program.title, cohort.name, len(statuses), statuses.count('confirmed'), done, failed, statuses.count('withdrawn'),
                     round(done * 100 / (done + failed)) if done + failed else None])
    certificates = TrainingCertificate.objects.filter(issued_on__range=(start, end))
    return Result(
        figures=[('Sessions', len(rows), ''), ('Inscriptions', sum(r[2] for r in rows), ''), ('Réussites', sum(r[4] for r in rows), ''),
                 ('Certificats délivrés', certificates.count(), f'{certificates.filter(status="revoked").count()} révoqué(s)')],
        charts=[Chart('Résultats par session', [r[1] for r in rows], [('Réussites', [r[4] for r in rows]), ('Non validés', [r[5] for r in rows]), ('Abandons', [r[6] for r in rows])])],
        tables=[Table('Sessions', ['Programme', 'Session', 'Inscrits', 'En cours', 'Réussites', 'Non validés', 'Abandons', 'Réussite (%)'], rows)])
