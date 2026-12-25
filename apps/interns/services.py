from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from apps.internships.models import Intern

from .models import InternAttendance


def visible_interns(user):
    """Coordinators see everyone, supervisors their interns, interns themselves."""
    if user.is_superuser or user.allows('internships.manage_internships'):
        return Intern.objects.all()
    return Intern.objects.filter(Q(user=user) | Q(mentor__user=user) | Q(cohort_membership__cohort__coordinator=user))


@transaction.atomic
def mark_day(cohort, user, date, absent):
    """Everyone active is present except the people ticked."""
    away, count = {i.pk for i in absent}, 0
    for member in cohort.members.select_related('intern'):
        intern = member.intern
        if intern.status == 'active' and intern.start_date <= date <= intern.end_date:
            InternAttendance.objects.update_or_create(intern=intern, date=date, defaults={
                'status': 'absent' if intern.pk in away else 'present', 'created_by': user})
            count += 1
    return f'Présence de {count} stagiaire(s) enregistrée.'


@transaction.atomic
def complete(cohort, user):
    cohort.status = 'completed'
    cohort.save()
    done = Intern.objects.filter(cohort_membership__cohort=cohort, status='active', end_date__lte=timezone.localdate())
    count = done.update(status='completed', completion_percentage=100)
    return f'Cohorte terminée, {count} stage(s) clôturé(s).'
