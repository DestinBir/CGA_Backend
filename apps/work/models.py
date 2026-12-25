"""Work inside a ``projects.Project``: tasks, discussion, files, time, activity."""
from decimal import Decimal

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import FileExtensionValidator, MaxValueValidator, MinValueValidator
from django.db import models
from django.db.models import Sum
from django.utils import timezone

from apps.access.models import AppendOnlyModel
from apps.organization.models import Stamped
from apps.core.utils.validators import validate_document_size

USER = settings.AUTH_USER_MODEL
FILES = [FileExtensionValidator(['pdf', 'doc', 'docx', 'xls', 'xlsx', 'ppt', 'pptx', 'txt', 'csv', 'odt', 'ods', 'odp',
                                 'jpg', 'jpeg', 'png', 'webp', 'zip']), validate_document_size]


class ProjectTask(Stamped):
    STATUS = [('todo', 'À faire'), ('in_progress', 'En cours'), ('review', 'En revue'), ('blocked', 'Bloquée'),
              ('done', 'Terminée')]
    PRIORITY = [('low', 'Basse'), ('medium', 'Moyenne'), ('high', 'Haute'), ('critical', 'Critique')]
    project = models.ForeignKey('projects.Project', on_delete=models.CASCADE, related_name='tasks', verbose_name='Projet')
    milestone = models.ForeignKey('projects.ProjectMilestone', on_delete=models.SET_NULL, null=True, blank=True,
                                  related_name='tasks', verbose_name='Jalon')
    parent = models.ForeignKey('self', on_delete=models.CASCADE, null=True, blank=True, related_name='subtasks',
                               verbose_name='Tâche parente')
    title = models.CharField('Titre', max_length=200)
    description = models.TextField('Description', blank=True)
    status = models.CharField('Statut', max_length=20, choices=STATUS, default='todo')
    priority = models.CharField('Priorité', max_length=20, choices=PRIORITY, default='medium')
    assignee = models.ForeignKey(USER, on_delete=models.SET_NULL, null=True, blank=True, related_name='project_tasks',
                                 verbose_name='Responsable')
    start_date = models.DateField('Début', null=True, blank=True)
    due_date = models.DateField('Échéance', null=True, blank=True)
    estimated_hours = models.DecimalField('Estimation (h)', max_digits=6, decimal_places=2, null=True, blank=True,
                                          validators=[MinValueValidator(Decimal('0'))])
    depends_on = models.ManyToManyField('self', symmetrical=False, blank=True, related_name='blocks',
                                        verbose_name='Dépend de')
    completed_at = models.DateTimeField('Terminée le', null=True, blank=True, editable=False)

    class Meta:
        ordering = ['status', 'due_date', '-pk']
        verbose_name = 'Tâche'
        verbose_name_plural = 'Tâches'
        indexes = [models.Index(fields=['project', 'status'], name='work_task_project_idx'),
                   models.Index(fields=['assignee', 'due_date'], name='work_task_assignee_idx')]

    def __str__(self):
        return self.title

    @property
    def is_overdue(self):
        return self.status != 'done' and self.due_date is not None and self.due_date < timezone.localdate()

    @property
    def spent_hours(self):
        return self.time_entries.exclude(status='rejected').aggregate(t=Sum('hours'))['t'] or Decimal('0')

    def clean(self):
        errors = {}
        if self.start_date and self.due_date and self.due_date < self.start_date:
            errors['due_date'] = "L'échéance doit suivre le début."
        if self.project_id:
            if self.milestone_id and self.milestone.project_id != self.project_id:
                errors['milestone'] = 'Ce jalon appartient à un autre projet.'
            if self.parent_id:
                if self.parent.project_id != self.project_id:
                    errors['parent'] = 'La tâche parente appartient à un autre projet.'
                ancestor = self.parent
                while ancestor is not None:
                    if ancestor.pk == self.pk:
                        errors['parent'] = 'Une tâche ne peut pas être sa propre parente.'
                        break
                    ancestor = ancestor.parent
        if errors:
            raise ValidationError(errors)


class TaskComment(Stamped):
    task = models.ForeignKey(ProjectTask, on_delete=models.CASCADE, related_name='comments', verbose_name='Tâche')
    body = models.TextField('Commentaire')

    class Meta:
        ordering = ['created_at']
        verbose_name = 'Commentaire'
        verbose_name_plural = 'Commentaires'

    def __str__(self):
        return self.body[:80]


class TaskAttachment(Stamped):
    task = models.ForeignKey(ProjectTask, on_delete=models.CASCADE, related_name='attachments', verbose_name='Tâche')
    title = models.CharField('Titre', max_length=200)
    file = models.FileField('Fichier', upload_to='work/attachments/%Y/%m/', validators=FILES)

    class Meta:
        ordering = ['-created_at']
        verbose_name = 'Pièce jointe'
        verbose_name_plural = 'Pièces jointes'

    def __str__(self):
        return self.title


class TimeEntry(Stamped):
    STATUS = [('submitted', 'Soumis'), ('approved', 'Approuvé'), ('rejected', 'Rejeté')]
    project = models.ForeignKey('projects.Project', on_delete=models.PROTECT, related_name='time_entries',
                                verbose_name='Projet')
    task = models.ForeignKey(ProjectTask, on_delete=models.SET_NULL, null=True, blank=True, related_name='time_entries',
                             verbose_name='Tâche')
    user = models.ForeignKey(USER, on_delete=models.PROTECT, related_name='time_entries', editable=False,
                             verbose_name='Collaborateur')
    date = models.DateField('Date', default=timezone.localdate)
    hours = models.DecimalField('Heures', max_digits=4, decimal_places=2, validators=[
        MinValueValidator(Decimal('0.25')), MaxValueValidator(Decimal('24'))])
    is_billable = models.BooleanField('Facturable', default=True)
    note = models.CharField('Travail effectué', max_length=255)
    status = models.CharField('Statut', max_length=20, choices=STATUS, default='submitted', editable=False)
    reviewed_by = models.ForeignKey(USER, on_delete=models.SET_NULL, null=True, blank=True, editable=False,
                                    related_name='+', verbose_name='Revu par')

    class Meta:
        ordering = ['-date', '-pk']
        verbose_name = 'Temps passé'
        verbose_name_plural = 'Temps passés'

    def __str__(self):
        return f'{self.hours} h — {self.project.name}'

    def clean(self):
        if self.task_id and self.project_id and self.task.project_id != self.project_id:
            raise ValidationError({'task': 'Cette tâche appartient à un autre projet.'})
        if self.date and self.date > timezone.localdate():
            raise ValidationError({'date': 'Le temps passé ne se déclare pas à l’avance.'})


class ProjectActivity(AppendOnlyModel):
    project = models.ForeignKey('projects.Project', on_delete=models.CASCADE, related_name='activities', verbose_name='Projet')
    task = models.ForeignKey(ProjectTask, on_delete=models.SET_NULL, null=True, blank=True, related_name='activities',
                             verbose_name='Tâche')
    actor = models.ForeignKey(USER, on_delete=models.SET_NULL, null=True, related_name='+', verbose_name='Par')
    summary = models.CharField('Activité', max_length=300)
    created_at = models.DateTimeField('Date', auto_now_add=True)

    class Meta:
        ordering = ['-created_at', '-pk']
        verbose_name = 'Activité'
        verbose_name_plural = 'Fil d’activité'

    def __str__(self):
        return self.summary
