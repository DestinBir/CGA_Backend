from django import forms
from django.core.exceptions import ValidationError
from django.utils import timezone

from apps.erp.resource import Action, Child, Resource, register, register_module
from apps.internships.models import Evaluation, Intern, Internship, Task, WeeklyReport

from . import services
from .models import CohortMember, InternAttendance, InternshipCohort, attendance_rate

register_module('internships', 'Stages', 'fa-graduation-cap', 25)


class Base(Resource):
    module = 'internships'
    lookup = 'intern__in'

    def scope(self, user, queryset):
        return queryset.filter(**{self.lookup: services.visible_interns(user)})


def day_fields(cohort):
    interns = Intern.objects.filter(cohort_membership__cohort=cohort, status='active')
    return {'date': forms.DateField(label='Date', initial=timezone.localdate),
            'absent': forms.ModelMultipleChoiceField(interns, label='Absents', required=False, widget=forms.CheckboxSelectMultiple)}


@register
class CohortResource(Resource):
    module = 'internships'
    model, slug, noun, icon = InternshipCohort, 'cohorts', 'cohort', 'fa-users-rectangle'
    list_display = ('name', 'department', 'coordinator', 'start_date', 'end_date', ('Effectif', lambda c: f'{c.members.count()} / {c.capacity}'), 'status')
    list_filter = ('status', 'department')
    search_fields = ('name',)
    select_related = ('department', 'coordinator')
    date_field = calendar_field = 'start_date'
    fields = ('name', 'department', 'coordinator', 'start_date', 'end_date', 'capacity', 'status', 'objectives')
    children = (Child(('internships', 'cohort-members'), 'cohort'),)
    actions = (Action('attendance', 'Faire l’appel', services.mark_day, 'update', lambda c: c.status == 'in_progress', fields=day_fields, style='primary', icon='fa-clipboard-check'),
               Action('complete', 'Clôturer', services.complete, 'update', lambda c: c.status == 'in_progress', icon='fa-flag-checkered',
                      confirm='Les stages arrivés à terme seront marqués comme terminés.'))


@register
class MemberResource(Base):
    model, slug, noun, icon = CohortMember, 'cohort-members', 'cohort', 'fa-user-group'
    list_display = ('intern', 'cohort', 'role')
    select_related = ('intern', 'cohort')
    search_fields = ('intern__full_name',)
    fields = ('cohort', 'intern', 'role')
    in_menu = False


@register
class InternResource(Base):
    model, slug, noun, icon = Intern, 'interns', 'intern', 'fa-user-graduate'
    lookup = 'pk__in'
    list_display = ('full_name', 'internship', 'mentor', 'start_date', 'end_date', 'status', ('Assiduité (%)', attendance_rate))
    list_filter = ('status', 'mentor')
    search_fields = ('full_name', 'university')
    select_related = ('internship', 'mentor__user')
    date_field = 'end_date'
    detail_fields = ('full_name', 'internship', 'mentor', 'university', 'start_date', 'end_date', 'status', 'completion_percentage', ('Assiduité (%)', attendance_rate))
    can_create = can_update = can_delete = False
    help_text = 'La fiche complète se modifie dans l’espace Stagiaires.'
    children = (Child(('internships', 'assignments'), 'intern'), Child(('internships', 'attendance'), 'intern'),
                Child(('internships', 'weekly-reports'), 'intern'), Child(('internships', 'assessments'), 'intern'))


@register
class AttendanceResource(Base):
    model, slug, noun, icon = InternAttendance, 'attendance', 'attendance', 'fa-clock'
    list_display = ('date', 'intern', 'status', 'note')
    list_filter = ('status', 'intern')
    search_fields = ('intern__full_name',)
    select_related = ('intern',)
    date_field = 'date'
    fields = ('intern', 'date', 'status', 'note')

    def before_save(self, obj, user, creating):
        if obj.intern.user_id == user.pk:
            raise ValidationError('Votre présence est saisie par votre encadrement.')


@register
class AssignmentResource(Base):
    model, slug, noun, icon = Task, 'assignments', 'assignment', 'fa-list-check'
    list_display = ('title', 'intern', 'status', 'due_date')
    list_filter = ('status', 'intern')
    search_fields = ('title', 'intern__full_name')
    select_related = ('intern',)
    date_field = calendar_field = 'due_date'
    board_field = 'status'
    fields = ('intern', 'title', 'status', 'due_date', 'description', 'mentor_feedback')


@register
class WeeklyReportResource(Base):
    model, slug, noun, icon = WeeklyReport, 'weekly-reports', 'weekly_report', 'fa-file-lines'
    list_display = ('intern', 'week_start', 'week_end', 'submitted_at')
    list_filter = ('intern',)
    search_fields = ('intern__full_name', 'summary')
    select_related = ('intern',)
    date_field = 'week_start'
    detail_fields = ('intern', 'week_start', 'week_end', 'attendance_days', 'submitted_at', 'summary', 'completed_tasks', 'blockers', 'next_steps', 'mentor_feedback')
    can_create = can_update = can_delete = False


@register
class AssessmentResource(Base):
    model, slug, noun, icon = Evaluation, 'assessments', 'assessment', 'fa-star-half-stroke'
    list_display = ('title', 'intern', 'technical_score', 'communication_score', 'autonomy_score', 'is_final')
    list_filter = ('is_final', 'intern')
    select_related = ('intern',)
    search_fields = ('title', 'intern__full_name')
    fields = ('intern', 'mentor', 'title', 'technical_score', 'communication_score', 'autonomy_score', 'is_final', 'feedback', 'recommendation')

    def before_save(self, obj, user, creating):
        if obj.intern.user_id == user.pk:
            raise ValidationError('Un stagiaire ne peut pas s’évaluer lui-même.')


@register
class OfferResource(Resource):
    module = 'internships'
    model, slug, noun, icon = Internship, 'programs', 'program', 'fa-briefcase'
    list_display = ('title', 'category', 'department', 'available_positions', 'deadline', 'status')
    list_filter = ('status', 'category', 'department')
    search_fields = ('title',)
    select_related = ('category', 'department')
    date_field = calendar_field = 'deadline'
    detail_fields = ('title', 'category', 'department', 'duration', 'location', 'work_mode', 'available_positions', 'deadline', 'status', 'description', 'responsibilities', 'requirements')
    can_create = can_update = can_delete = False
    help_text = 'Les offres se publient dans l’espace Stages du tableau de bord.'
    children = (Child(('internships', 'interns'), 'internship'),)
