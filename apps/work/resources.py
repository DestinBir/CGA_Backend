from django.core.exceptions import PermissionDenied, ValidationError

from apps.erp.resource import Action, Child, Resource, register, register_module
from apps.projects.models import Project, ProjectDocument, ProjectMilestone

from . import services
from .models import ProjectActivity, ProjectTask, TaskAttachment, TaskComment, TimeEntry

register_module('projects', 'Projets', 'fa-diagram-project', 30)


class Base(Resource):
    module = 'projects'
    lookup = 'project__in'

    def scope(self, user, queryset):
        return queryset.filter(**{self.lookup: services.visible_projects(user)})

    def project_of(self, obj):
        return obj.project

    def before_save(self, obj, user, creating):
        services.require_member(user, self.project_of(obj))


@register
class ProjectResource(Base):
    model, slug, noun, icon = Project, 'projects', 'project', 'fa-diagram-project'
    list_display = ('name', 'client', 'project_manager', 'status', 'priority', ('Avancement', lambda p: f'{p.progress_percent} %'), 'deadline')
    list_filter = ('status', 'priority', 'project_manager')
    search_fields = ('name', 'project_code', 'client__name')
    select_related = ('client', 'project_manager', 'service')
    date_field = calendar_field = 'deadline'
    board_field = 'status'
    fields = ('name', 'client', 'service', 'description', 'budget', 'currency', 'billing_model', 'contract_reference',
              'status', 'priority', 'start_date', 'deadline', 'project_manager', 'team_members', 'notes')
    detail_fields = ('project_code', *fields[:3], 'status', 'priority', ('Avancement', lambda p: f'{p.progress_percent} %'),
                     'billing_model', 'budget', 'currency', 'start_date', 'deadline', 'completion_date', 'project_manager',
                     'team_members', 'description', 'notes')
    sensitive = {'budget': 'projects.view_budget'}
    can_delete = False
    extra_permissions = ((services.ALL, "Voir et gérer tous les projets de l'entreprise", True),)
    children = (Child(('projects', 'tasks'), 'project'), Child(('projects', 'milestones'), 'project'),
                Child(('projects', 'time'), 'project'), Child(('projects', 'documents'), 'project'),
                Child(('projects', 'activity'), 'project'))

    def scope(self, user, queryset):
        return queryset.filter(pk__in=services.visible_projects(user))

    def before_save(self, obj, user, creating):
        if not creating and not services.managed_projects(user).filter(pk=obj.pk).exists():
            raise PermissionDenied('Seul le responsable du projet peut le modifier.')
        if creating and obj.project_manager_id is None:
            obj.project_manager = user
        obj._was = None if creating else Project.objects.get(pk=obj.pk).get_status_display()

    def after_save(self, obj, user, creating):
        if creating:
            services.record(obj, 'Projet créé', user)
        elif obj._was != obj.get_status_display():
            services.record(obj, f'Statut : {obj._was} → {obj.get_status_display()}', user)

    def move(self, obj, value, user):
        self.before_save(obj, user, False)
        obj.status = value
        obj.full_clean(exclude=['service', 'project_manager'])
        obj.save()
        self.after_save(obj, user, False)


@register
class TaskResource(Base):
    model, slug, noun, icon = ProjectTask, 'tasks', 'task', 'fa-list-check'
    list_display = ('title', 'project', 'assignee', 'status', 'priority', 'due_date')
    list_filter = ('status', 'priority', 'project', 'assignee')
    search_fields = ('title', 'description', 'project__name')
    select_related = ('project', 'assignee', 'parent')
    date_field = calendar_field = 'due_date'
    board_field = 'status'
    fields = ('project', 'title', 'assignee', 'status', 'priority', 'start_date', 'due_date', 'estimated_hours',
              'milestone', 'parent', 'depends_on', 'description')
    detail_fields = ('project', 'status', 'priority', 'assignee', 'start_date', 'due_date', 'estimated_hours',
                     ('Temps passé (h)', 'spent_hours'), 'milestone', 'parent', 'depends_on', 'completed_at',
                     'created_by', 'description')
    children = (Child(('projects', 'tasks'), 'parent', 'Sous-tâches'), Child(('projects', 'comments'), 'task'),
                Child(('projects', 'attachments'), 'task'), Child(('projects', 'time'), 'task'))

    def before_save(self, obj, user, creating):
        super().before_save(obj, user, creating)
        obj._previous = None if creating else ProjectTask.objects.get(pk=obj.pk)

    def after_save(self, obj, user, creating):
        services.track_task(obj, obj._previous, user)

    def move(self, obj, value, user):
        services.move_task(obj, value, user)

    def get_initial(self, request):
        """A sub-task starts in its parent's project."""
        initial = super().get_initial(request)
        if str(initial.get('parent', '')).isdigit():
            initial['project'] = ProjectTask.objects.filter(pk=initial['parent']).values_list('project', flat=True).first()
        return initial


class OnTask(Base):
    lookup = 'task__project__in'

    def project_of(self, obj):
        return obj.task.project

    def is_locked(self, obj):
        return False


class OwnContent(OnTask):
    """Only its author may change a contribution."""

    def before_save(self, obj, user, creating):
        super().before_save(obj, user, creating)
        if not creating and obj.created_by_id != user.pk:
            raise PermissionDenied('Seul l’auteur peut modifier ce contenu.')


@register
class CommentResource(OwnContent):
    model, slug, noun, icon = TaskComment, 'comments', 'task_comment', 'fa-comments'
    list_display = ('body', 'task', 'created_by', 'created_at')
    search_fields = ('body', 'task__title')
    select_related = ('task', 'created_by')
    fields = ('task', 'body')
    detail_fields = ('task', 'created_by', 'created_at', 'body')
    in_menu = False

    def after_save(self, obj, user, creating):
        if creating:
            services.commented(obj, user)


@register
class AttachmentResource(OwnContent):
    model, slug, noun, icon = TaskAttachment, 'attachments', 'task_attachment', 'fa-paperclip'
    list_display = ('title', 'task', 'file', 'created_by', 'created_at')
    search_fields = ('title', 'task__title')
    select_related = ('task', 'created_by')
    fields = ('task', 'title', 'file')
    in_menu = False


@register
class MilestoneResource(Base):
    model, slug, noun, icon = ProjectMilestone, 'milestones', 'milestone', 'fa-flag-checkered'
    title, title_plural = 'Jalon', 'Jalons'
    list_display = ('title', 'project', 'due_date', 'completed', 'completed_date')
    list_filter = ('project', 'completed')
    search_fields = ('title', 'project__name')
    select_related = ('project',)
    date_field = calendar_field = 'due_date'
    fields = ('project', 'title', 'due_date', 'completed', 'completed_date', 'description')


@register
class ProjectDocumentResource(Base):
    model, slug, noun, icon = ProjectDocument, 'documents', 'project_document', 'fa-folder-open'
    list_display = ('title', 'project', 'document', 'uploaded_by', 'uploaded_at')
    list_filter = ('project',)
    search_fields = ('title', 'project__name')
    select_related = ('project', 'uploaded_by')
    fields = ('project', 'title', 'document')
    in_menu = False


@register
class TimeResource(Base):
    model, slug, noun, icon = TimeEntry, 'time', 'time_entry', 'fa-stopwatch'
    list_display = ('date', 'user', 'project', 'task', 'hours', 'is_billable', 'status', 'note')
    list_filter = ('status', 'project', 'user', 'is_billable')
    search_fields = ('note', 'project__name', 'task__title')
    select_related = ('project', 'task', 'user')
    date_field = 'date'
    fields = ('project', 'task', 'date', 'hours', 'is_billable', 'note')
    detail_fields = ('user', *fields[:-1], 'status', 'reviewed_by', 'note')
    actions = (Action('approve', 'Approuver', services.approve_time, 'approve', lambda t: t.status == 'submitted', style='primary', icon='fa-check'),
               Action('reject', 'Rejeter', services.reject_time, 'approve', lambda t: t.status == 'submitted', style='danger', icon='fa-xmark'))

    def get_initial(self, request):
        initial = super().get_initial(request)
        if str(initial.get('task', '')).isdigit():
            initial['project'] = ProjectTask.objects.filter(pk=initial['task']).values_list('project', flat=True).first()
        return initial

    def is_locked(self, obj):
        return obj.status == 'approved'

    def before_save(self, obj, user, creating):
        super().before_save(obj, user, creating)
        if creating:
            obj.user = user
        elif obj.user_id != user.pk:
            raise PermissionDenied('Seul son auteur peut modifier une déclaration de temps.')
        obj.status = 'submitted'
        declared = sum(TimeEntry.objects.filter(user=obj.user, date=obj.date).exclude(pk=obj.pk).exclude(
            status='rejected').values_list('hours', flat=True))
        if declared + obj.hours > 24:
            raise ValidationError({'hours': 'Plus de 24 heures déclarées ce jour-là.'})


@register
class ActivityResource(Base):
    model, slug, noun, icon = ProjectActivity, 'activity', 'activity', 'fa-timeline'
    list_display = ('summary', 'project', 'actor', 'created_at')
    list_filter = ('project', 'actor')
    search_fields = ('summary', 'project__name')
    select_related = ('project', 'actor')
    date_field = 'created_at'
    detail_fields = ('summary', 'project', 'task', 'actor', 'created_at')
    can_create = can_update = can_delete = False
