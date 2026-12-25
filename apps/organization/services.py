from django.db import transaction
from django.utils import timezone

from apps.access.audit import clean_changes
from apps.notifications.models import Category
from apps.notifications.services import notify

from .models import OrganizationChange


def record_change(kind, summary, user, before=None, after=None):
    return OrganizationChange.objects.create(kind=kind, summary=summary[:300], changed_by=user,
                                             before=clean_changes(before), after=clean_changes(after))


@transaction.atomic
def publish_announcement(announcement, user):
    from apps.accounts.models import User

    announcement.status = 'published'
    announcement.published_at = timezone.now()
    announcement.save(update_fields=['status', 'published_at', 'updated_at'])
    audience = User.objects.filter(is_active=True).exclude(role='internship')
    if announcement.department_id:
        audience = audience.filter(employee__department=announcement.department)
    count = notify(audience, announcement.title, announcement.body[:500], category=Category.ANNOUNCEMENT,
                   link=f'/erp/organization/announcements/{announcement.pk}/')
    return f'Annonce publiée auprès de {count} personne(s).'


def archive_announcement(announcement, user):
    announcement.status = 'archived'
    announcement.save(update_fields=['status', 'updated_at'])


def department_tree():
    """Nested departments with head count, for the organisation chart."""
    from apps.internships.models import Department

    departments = list(Department.objects.filter(is_active=True).select_related('detail__head', 'detail__branch'))
    children = {}
    for department in departments:
        detail = getattr(department, 'detail', None)
        children.setdefault(detail.parent_id if detail else None, []).append(department)

    def build(parent):
        return [{'department': d, 'detail': getattr(d, 'detail', None), 'positions': d.positions.count(),
                 'employees': list(d.employees.filter(status__in=['active', 'on_leave']).select_related('position')),
                 'children': build(d.pk)} for d in children.get(parent, [])]
    return build(None)
