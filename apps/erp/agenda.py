"""What is due and what waits for a decision, across every module.

Reminders (background) and the executive dashboard read the same definitions.
"""
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from typing import Callable

from django.apps import apps
from django.urls import reverse
from django.utils import timezone

from apps.access.services import can
from apps.notifications.models import Category

from .resource import get_resource, registry

PENDING = ('pending', 'submitted')


@dataclass(frozen=True)
class Source:
    label: str
    resource: tuple
    field: str
    filters: dict
    category: str
    people: Callable = lambda obj: ()     # persons in charge
    permission: str = ''                  # everyone holding it
    url_name: str = ''                    # page outside the ERP modules; resource is then (app, model)

    def rows(self, user=None):
        """Records the person may open, or None when the subject is closed to them."""
        if self.url_name:
            allowed = user is None or can(user, self.permission)
            return apps.get_model(*self.resource)._default_manager.all() if allowed else None
        resource = get_resource(*self.resource)
        if user is None:
            return resource.get_queryset()
        return resource.visible(user) if resource.is_reachable(user) else None


@dataclass
class Deadline:
    source: Source
    object: object
    on: date

    @property
    def url(self):
        if self.source.url_name:
            return reverse(self.source.url_name, args=[self.object.pk])
        return get_resource(*self.source.resource).url('detail', self.object.pk)

    @property
    def label(self):
        return self.source.label


def _project_team(project):
    return [project.project_manager]


D, H, F, P, R = Category.DEADLINE, Category.HR, Category.FINANCE, Category.PROJECT, Category.RECRUITMENT
SOURCES = (
    Source('Livraison de projet', ('projects', 'projects'), 'deadline', {'status__in': ('draft', 'review', 'active', 'on_hold')},
           P, _project_team),
    Source('Tâche', ('projects', 'tasks'), 'due_date', {'status__in': ('todo', 'in_progress', 'review', 'blocked')}, P, lambda t: [t.assignee]),
    Source('Jalon', ('projects', 'milestones'), 'due_date', {'completed': False}, P, lambda m: _project_team(m.project)),
    Source('Facture client', ('finance', 'Invoice'), 'due_date', {'status__in': ('sent', 'partially_paid', 'overdue')}, F,
           permission='finance.manage_finance', url_name='dashboard:invoice_detail'),
    Source('Facture fournisseur', ('accounting', 'bills'), 'due_date', {'status__in': ('approved', 'partial')}, F, permission='accounting.update_bill'),
    Source('Contrat de travail', ('hr', 'contracts'), 'end_date', {'status': 'active'}, H, permission='hr.update_contract'),
    Source('Document d’employé', ('hr', 'employee-documents'), 'expires_on', {}, H, permission='hr.update_employee_document'),
    Source('Intégration ou départ', ('hr', 'lifecycle-tasks'), 'due_date', {'status': 'todo'}, H, lambda t: [t.assignee]),
    Source('Entretien', ('recruitment', 'interviews'), 'scheduled_at', {'status': 'scheduled'}, R, lambda i: i.interviewers.all()),
    Source('Offre d’embauche', ('recruitment', 'offers'), 'expires_on', {'status': 'sent'}, R, lambda o: [o.candidacy.recruiter]),
    Source('Relance', ('crm', 'follow-ups'), 'due_date', {'status': 'todo'}, D, lambda f: [f.assignee]),
    Source('Proposition commerciale', ('crm', 'proposals'), 'valid_until', {'status': 'sent'}, D, lambda p: [p.opportunity.owner]),
    Source('Contrat client', ('crm', 'contracts'), 'end_date', {'status': 'active'}, D, permission='crm.update_contract'),
    Source('Document', ('documents', 'documents'), 'expires_on', {'status': 'approved'}, D, lambda d: [d.owner]),
    Source('Version de produit', ('products', 'releases'), 'planned_for', {'status__in': ('planned', 'testing')}, P,
           lambda r: [r.product.owner, r.product.tech_lead]),
    Source('Maintenance', ('products', 'maintenance'), 'starts_at', {'status': 'scheduled'}, P, lambda m: [m.responsible]),
    Source('Travail de stagiaire', ('internships', 'assignments'), 'due_date', {'status__in': ('todo', 'in_progress', 'review', 'blocked')}, D,
           lambda t: [t.intern.user]),
    Source('Fin de stage', ('internships', 'interns'), 'end_date', {'status': 'active'}, D, permission='internships.manage_internships'),
)


def _rows(source, queryset, start, end):
    field = queryset.model._meta.get_field(source.field)
    lookup = f'{source.field}__date' if field.get_internal_type() == 'DateTimeField' else source.field
    return queryset.filter(**source.filters, **{f'{lookup}__gte': start, f'{lookup}__lte': end}).order_by(source.field)


def _day(value):
    return timezone.localtime(value).date() if isinstance(value, datetime) else value


def deadlines(start, end, user=None, limit=None):
    """Everything due between two days; with a user, only what they may open."""
    found = []
    for source in SOURCES:
        queryset = source.rows(user)
        if queryset is None:
            continue
        rows = _rows(source, queryset, start, end)
        found += [Deadline(source, obj, _day(getattr(obj, source.field))) for obj in (rows[:limit] if limit else rows)]
    found.sort(key=lambda d: d.on)
    return found[:limit] if limit else found


def approvals(user):
    """[(resource, count, url)] of records this person can decide on."""
    result = []
    for resource in registry.values():
        action = next((a for a in resource.actions if a.name == 'approve'), None)
        if action is None or not resource.allowed(user, action.permission):
            continue
        count = resource.visible(user).filter(status__in=PENDING).count()
        if count:
            values = {v for v, _ in resource.model._meta.get_field('status').choices}
            status = next(v for v in PENDING if v in values)
            result.append({'resource': resource, 'count': count, 'url': f'{resource.url()}?status={status}'})
    return result


def week(today=None):
    today = today or timezone.localdate()
    return today, today + timedelta(days=7)
