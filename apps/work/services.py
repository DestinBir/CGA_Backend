from django.core.exceptions import PermissionDenied, ValidationError
from django.db.models import Q
from django.utils import timezone

from apps.access.services import object_rule_ids
from apps.notifications.models import Category
from apps.notifications.services import notify
from apps.projects.models import Project

from .models import ProjectActivity, ProjectTask

ALL = 'projects.view_all_projects'


def visible_projects(user, code='projects.view_project'):
    """Projects a person manages, works on, or was individually granted."""
    if user.is_superuser or user.allows(ALL):
        return Project.objects.all()
    granted, denied = object_rule_ids(user, code, Project)
    return Project.objects.filter(
        Q(pk__in=Project.objects.filter(Q(project_manager=user) | Q(team_members=user)).values('pk')) | Q(pk__in=granted)
    ).exclude(pk__in=denied)


def managed_projects(user):
    """Projects whose settings and team a person may change."""
    if user.is_superuser or user.allows(ALL):
        return Project.objects.all()
    granted, denied = object_rule_ids(user, 'projects.update_project', Project)
    return Project.objects.filter(Q(project_manager=user) | Q(pk__in=granted)).exclude(pk__in=denied)


def require_member(user, project):
    if not visible_projects(user).filter(pk=project.pk).exists():
        raise PermissionDenied('Vous ne participez pas à ce projet.')


def record(project, summary, user, task=None):
    ProjectActivity.objects.create(project=project, task=task, actor=user, summary=summary[:300])


def refresh_progress(project):
    """With tasks, progress is the share of finished ones; without, it stays manual."""
    total = project.tasks.filter(parent=None).count()
    if total:
        done = project.tasks.filter(parent=None, status='done').count()
        Project.objects.filter(pk=project.pk).update(progress_percent=round(done * 100 / total), updated_at=timezone.now())


def check_dependencies(task):
    others = list(task.depends_on.all())
    if any(o.project_id != task.project_id for o in others):
        raise ValidationError({'depends_on': 'Une dépendance appartient à un autre projet.'})
    seen, stack = set(), others
    while stack:
        current = stack.pop()
        if current.pk == task.pk:
            raise ValidationError({'depends_on': 'Ces dépendances formeraient une boucle.'})
        if current.pk not in seen:
            seen.add(current.pk)
            stack.extend(current.depends_on.all())


def check_completion(task):
    if task.status == 'done':
        open_tasks = (task.depends_on.exclude(status='done') | task.subtasks.exclude(status='done')).distinct()
        if open_tasks.exists():
            raise ValidationError('Terminez d’abord : ' + ', '.join(str(t) for t in open_tasks[:3]) + '.')


def track_task(task, previous, user):
    """After any save: stamp, log, notify."""
    check_dependencies(task)
    if previous is None or previous.status != task.status:
        check_completion(task)
    stamp = (task.completed_at or timezone.now()) if task.status == 'done' else None
    if stamp != task.completed_at:
        ProjectTask.objects.filter(pk=task.pk).update(completed_at=stamp)
        task.completed_at = stamp
    if previous is None:
        record(task.project, f'Tâche créée : {task}', user, task)
    elif previous.status != task.status:
        record(task.project, f'{task} : {previous.get_status_display()} → {task.get_status_display()}', user, task)
    if task.assignee_id and task.assignee_id != user.pk and (previous is None or previous.assignee_id != task.assignee_id):
        _tell([task.assignee], 'Tâche attribuée', f'{task} ({task.project.name})', task)
    refresh_progress(task.project)


def _tell(users, title, message, task):
    from apps.erp.resource import get_resource
    notify(users, title, message, category=Category.PROJECT, link=get_resource('projects', 'tasks').url('detail', task.pk))


def move_task(task, status, user):
    previous = ProjectTask.objects.get(pk=task.pk)
    task.status = status
    task.full_clean(exclude=['depends_on'])
    task.save()
    track_task(task, previous, user)


def commented(comment, user):
    task = comment.task
    people = {p for p in (task.assignee, task.created_by, task.project.project_manager) if p and p.pk != user.pk}
    record(task.project, f'Commentaire sur {task}', user, task)
    _tell(people, 'Nouveau commentaire', f'{task} : {comment.body[:150]}', task)


def review_time(entry, user, status):
    if entry.user_id == user.pk and not user.is_superuser:
        raise PermissionDenied('Une autre personne doit valider vos heures.')
    if not managed_projects(user).filter(pk=entry.project_id).exists():
        raise PermissionDenied('Vous ne dirigez pas ce projet.')
    entry.status, entry.reviewed_by = status, user
    entry.save()


def approve_time(entry, user):
    review_time(entry, user, 'approved')
    return 'Temps approuvé.'


def reject_time(entry, user):
    review_time(entry, user, 'rejected')
    return 'Temps rejeté.'
