"""Cohorts, attendance and history on top of the ``internships`` app."""
from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.utils import timezone

from apps.organization.models import Stamped

USER = settings.AUTH_USER_MODEL


class InternshipCohort(Stamped):
    STATUS = [('planned', 'Planifiée'), ('in_progress', 'En cours'), ('completed', 'Terminée'), ('cancelled', 'Annulée')]
    name = models.CharField('Nom', max_length=150, unique=True)
    department = models.ForeignKey('internships.Department', on_delete=models.PROTECT, null=True, blank=True, related_name='internship_cohorts', verbose_name='Département')
    coordinator = models.ForeignKey(USER, on_delete=models.SET_NULL, null=True, blank=True, related_name='internship_cohorts', verbose_name='Coordination')
    start_date = models.DateField('Début')
    end_date = models.DateField('Fin')
    capacity = models.PositiveIntegerField('Places', default=10)
    status = models.CharField('Statut', max_length=20, choices=STATUS, default='planned')
    objectives = models.TextField('Objectifs', blank=True)

    class Meta:
        ordering = ['-start_date']
        verbose_name = 'Cohorte de stage'
        verbose_name_plural = 'Cohortes de stage'

    def __str__(self):
        return self.name

    def clean(self):
        if self.start_date and self.end_date and self.end_date < self.start_date:
            raise ValidationError({'end_date': 'La fin doit suivre le début.'})


class CohortMember(Stamped):
    cohort = models.ForeignKey(InternshipCohort, on_delete=models.CASCADE, related_name='members', verbose_name='Cohorte')
    intern = models.OneToOneField('internships.Intern', on_delete=models.CASCADE, related_name='cohort_membership', verbose_name='Stagiaire')
    role = models.CharField('Rôle dans la cohorte', max_length=100, blank=True)

    class Meta:
        ordering = ['intern__full_name']
        verbose_name = 'Membre de cohorte'
        verbose_name_plural = 'Membres de cohorte'

    def __str__(self):
        return str(self.intern)

    def clean(self):
        if self.cohort_id and self.cohort.members.exclude(pk=self.pk).count() >= self.cohort.capacity:
            raise ValidationError({'cohort': 'Cette cohorte est complète.'})


class InternAttendance(Stamped):
    STATUS = [('present', 'Présent'), ('late', 'En retard'), ('remote', 'À distance'), ('excused', 'Excusé'), ('absent', 'Absent')]
    intern = models.ForeignKey('internships.Intern', on_delete=models.CASCADE, related_name='attendance', verbose_name='Stagiaire')
    date = models.DateField('Date', default=timezone.localdate)
    status = models.CharField('Présence', max_length=20, choices=STATUS, default='present')
    note = models.CharField('Remarque', max_length=255, blank=True)

    class Meta:
        ordering = ['-date', 'intern__full_name']
        verbose_name = 'Présence de stagiaire'
        verbose_name_plural = 'Présences des stagiaires'
        constraints = [models.UniqueConstraint(fields=['intern', 'date'], name='intern_one_attendance_per_day',
                                               violation_error_message='La présence de ce jour est déjà saisie.')]

    def __str__(self):
        return f'{self.intern} — {self.date:%d/%m/%Y}'

    def clean(self):
        if self.date and self.date > timezone.localdate():
            raise ValidationError({'date': 'La présence ne se saisit pas à l’avance.'})
        if self.intern_id and self.date and not self.intern.start_date <= self.date <= self.intern.end_date:
            raise ValidationError({'date': 'Cette date est hors de la période de stage.'})


def attendance_rate(intern):
    """Share of attended days among recorded ones; excused days do not count."""
    rows = list(intern.attendance.exclude(status='excused').values_list('status', flat=True))
    return round(sum(s != 'absent' for s in rows) * 100 / len(rows)) if rows else None
