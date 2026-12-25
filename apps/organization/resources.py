from django.db.models import Q

from apps.erp.resource import Action, Child, Resource, register, register_module
from apps.internships.models import Department

from . import services
from .models import Announcement, Branch, CompanyProfile, DepartmentDetail, JobPosition, OrganizationChange, Team

register_module('organization', 'Organisation', 'fa-sitemap', 10, links=[
    ('Organigramme', 'organization:chart', 'fa-sitemap', 'organization.view_department')])


class Base(Resource):
    module = 'organization'


@register
class CompanyResource(Base):
    model, slug, noun, icon = CompanyProfile, 'company', 'company', 'fa-building'
    list_display = ('legal_name', 'legal_form', 'registration_number', 'email', 'phone')
    fields = ('legal_name', 'trade_name', 'legal_form', 'registration_number', 'tax_number', 'national_id',
              'founded_on', 'email', 'phone', 'website', 'base_currency', 'address')
    can_delete = False


@register
class BranchResource(Base):
    model, slug, noun, icon = Branch, 'branches', 'branch', 'fa-location-dot'
    list_display = ('name', 'code', 'city', 'country', 'is_headquarters', 'is_active')
    list_filter = ('is_active',)
    search_fields = ('name', 'code', 'city')
    fields = ('name', 'code', 'city', 'country', 'phone', 'is_headquarters', 'is_active', 'address')
    children = (Child(('organization', 'department-details'), 'branch'),)


@register
class DepartmentResource(Base):
    model, slug, noun, icon = Department, 'departments', 'department', 'fa-people-roof'
    list_display = ('name', ('Responsable', 'detail__head'), ('Parent', 'detail__parent'), 'is_active')
    list_filter = ('is_active',)
    search_fields = ('name', 'description')
    fields = ('name', 'is_active', 'description')
    children = (Child(('organization', 'department-details'), 'department',
                      can_add=lambda d: not hasattr(d, 'detail')),
                Child(('organization', 'positions'), 'department'),
                Child(('organization', 'teams'), 'department'), Child(('hr', 'employees'), 'department'))


@register
class DepartmentDetailResource(Base):
    model, slug, noun, icon = DepartmentDetail, 'department-details', 'department', 'fa-diagram-project'
    list_display = ('department', 'parent', 'head', 'branch', 'cost_center')
    fields = ('department', 'parent', 'head', 'branch', 'cost_center')
    select_related = ('department', 'parent', 'head', 'branch')
    in_menu = False

    def before_save(self, obj, user, creating):
        old = None if creating else DepartmentDetail.objects.get(pk=obj.pk)
        before = {'parent': old.parent, 'head': old.head, 'branch': old.branch} if old else {}
        after = {'parent': obj.parent, 'head': obj.head, 'branch': obj.branch}
        if before != after:
            services.record_change('department', f'Rattachement de {obj.department}', user, before, after)


@register
class PositionResource(Base):
    model, slug, noun, icon = JobPosition, 'positions', 'position', 'fa-id-badge'
    list_display = ('title', 'department', 'grade', 'headcount', 'is_active')
    list_filter = ('department', 'is_active')
    search_fields = ('title', 'grade')
    select_related = ('department',)
    fields = ('title', 'department', 'grade', 'headcount', 'is_active', 'description')
    children = (Child(('hr', 'employees'), 'position'),)


@register
class TeamResource(Base):
    model, slug, noun, icon = Team, 'teams', 'team', 'fa-people-group'
    list_display = ('name', 'department', 'lead', 'is_active')
    list_filter = ('department', 'is_active')
    search_fields = ('name', 'purpose')
    select_related = ('department', 'lead')
    fields = ('name', 'department', 'lead', 'is_active', 'members', 'purpose')


@register
class AnnouncementResource(Base):
    model, slug, noun, icon = Announcement, 'announcements', 'announcement', 'fa-bullhorn'
    list_display = ('title', 'department', 'status', 'is_pinned', 'published_at', 'expires_at')
    list_filter = ('status', 'department')
    search_fields = ('title', 'body')
    select_related = ('department',)
    fields = ('title', 'department', 'expires_at', 'is_pinned', 'body')
    detail_fields = ('title', 'status', 'department', 'published_at', 'expires_at', 'is_pinned', 'body')
    actions = (
        Action('publish', 'Publier', services.publish_announcement, 'approve', lambda o: o.status == 'draft',
               style='primary', icon='fa-paper-plane'),
        Action('archive', 'Archiver', services.archive_announcement, 'update', lambda o: o.status == 'published',
               icon='fa-box-archive'),
    )

    def scope(self, user, queryset):
        if user.allows('organization.update_announcement'):
            return queryset
        return queryset.filter(Q(pk__in=Announcement.current_for(user).order_by().values('pk')))


@register
class ChangeResource(Base):
    model, slug, noun, icon = OrganizationChange, 'changes', 'change', 'fa-clock-rotate-left'
    list_display = ('created_at', 'summary', 'kind', 'changed_by')
    detail_fields = ('created_at', 'summary', 'kind', 'changed_by', 'before', 'after')
    search_fields = ('summary',)
    date_field = 'created_at'
    can_create = can_update = can_delete = False
