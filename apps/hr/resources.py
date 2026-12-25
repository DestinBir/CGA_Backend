from django import forms
from django.core.exceptions import ValidationError
from django.utils import timezone

from apps.erp.resource import Action, Child, Resource, register, register_module

from . import services
from .models import (
    Attendance, Employee, EmployeeDocument, EmploymentContract, EmploymentHistory, LeaveRequest, LeaveType,
    LifecycleTask, PerformanceReview, SalaryRecord,
)

register_module('hr', 'Ressources humaines', 'fa-user-tie', 20)
PERSONAL = 'hr.view_personal_data'
SALARY = 'hr.view_salary'


class Base(Resource):
    module = 'hr'

    def scope(self, user, queryset):
        return services.own_or_managed(user, queryset)


def note_field(required, label='Commentaire'):
    return lambda obj: {'note': forms.CharField(label=label, max_length=255, required=required)}


@register
class EmployeeResource(Base):
    model, slug, noun, icon = Employee, 'employees', 'employee', 'fa-address-card'
    list_display = (('Nom', 'full_name'), 'employee_number', 'department', 'position', 'manager', 'status', 'hired_on')
    list_filter = ('status', 'department', 'branch')
    search_fields = ('first_name', 'last_name', 'employee_number', 'work_email')
    select_related = ('department', 'position', 'manager', 'branch')
    date_field = 'hired_on'
    fields = ('first_name', 'last_name', 'user', 'work_email', 'work_phone', 'department', 'position', 'branch',
              'manager', 'hired_on', 'birth_date', 'gender', 'national_id', 'personal_email', 'personal_phone',
              'emergency_contact', 'home_address')
    detail_fields = ('employee_number', 'status') + fields + ('left_on',)
    sensitive = {f: PERSONAL for f in ('birth_date', 'gender', 'national_id', 'personal_email', 'personal_phone',
                                       'emergency_contact', 'home_address')}
    extra_verbs = ('manage',)
    can_delete = False
    help_text = "Un employé n'est jamais supprimé : enregistrez sa sortie pour conserver l'historique."
    children = (Child(('hr', 'contracts'), 'employee'), Child(('hr', 'salaries'), 'employee'),
                Child(('hr', 'leave-requests'), 'employee'), Child(('hr', 'reviews'), 'employee'),
                Child(('hr', 'employee-documents'), 'employee'), Child(('hr', 'lifecycle-tasks'), 'employee'),
                Child(('hr', 'attendance'), 'employee'), Child(('hr', 'history'), 'employee'))
    actions = (
        Action('onboard', "Lancer l'intégration", services.start_onboarding, 'manage',
               lambda e: e.status == 'active', icon='fa-user-plus'),
        Action('offboard', 'Préparer le départ', services.start_offboarding, 'manage',
               lambda e: e.status != 'terminated', icon='fa-list-check'),
        Action('terminate', 'Enregistrer la sortie', services.terminate, 'manage', lambda e: e.status != 'terminated',
               fields=lambda e: {'left_on': forms.DateField(label='Date de sortie', initial=timezone.localdate),
                                 'reason': forms.CharField(label='Motif', max_length=255)},
               style='danger', icon='fa-right-from-bracket',
               confirm="Le contrat en vigueur sera résilié et le compte de l'employé suspendu."),
    )

    def scope(self, user, queryset):
        return services.own_or_managed(user, queryset, prefix='')

    def before_save(self, obj, user, creating):
        obj._previous = None if creating else Employee.objects.get(pk=obj.pk)

    def after_save(self, obj, user, creating):
        services.track_employee(obj, obj._previous, user)


@register
class ContractResource(Base):
    model, slug, noun, icon = EmploymentContract, 'contracts', 'contract', 'fa-file-contract'
    list_display = ('employee', 'contract_type', 'position', 'start_date', 'end_date', 'salary', 'currency', 'status')
    list_filter = ('status', 'contract_type')
    search_fields = ('employee__first_name', 'employee__last_name')
    select_related = ('employee', 'position')
    fields = ('employee', 'contract_type', 'position', 'start_date', 'end_date', 'salary', 'currency', 'weekly_hours',
              'document', 'terms')
    detail_fields = ('status',) + fields
    sensitive = {'salary': SALARY}
    sensitive_module = True
    extra_verbs = ('manage',)
    actions = (
        Action('activate', 'Mettre en vigueur', services.activate_contract, 'manage', lambda c: c.status == 'draft',
               style='primary', icon='fa-check'),
        Action('terminate', 'Résilier', services.terminate_contract, 'manage', lambda c: c.status == 'active',
               fields=lambda c: {'end_date': forms.DateField(label='Date de fin', initial=timezone.localdate),
                                 'reason': forms.CharField(label='Motif', max_length=255)},
               style='danger', icon='fa-ban'),
    )

    def is_locked(self, obj):
        return obj.status != 'draft'


@register
class EmployeeDocumentResource(Base):
    model, slug, noun, icon = EmployeeDocument, 'employee-documents', 'employee_document', 'fa-folder-open'
    list_display = ('title', 'employee', 'kind', 'file', 'expires_on')
    list_filter = ('kind',)
    search_fields = ('title', 'employee__last_name')
    select_related = ('employee',)
    fields = ('employee', 'title', 'kind', 'file', 'expires_on')
    sensitive_module = True


@register
class AttendanceResource(Base):
    model, slug, noun, icon = Attendance, 'attendance', 'attendance', 'fa-clock'
    list_display = ('employee', 'date', 'status', 'check_in', 'check_out', ('Heures', 'hours'))
    list_filter = ('status', 'employee')
    search_fields = ('employee__first_name', 'employee__last_name')
    select_related = ('employee',)
    date_field = 'date'
    fields = ('employee', 'date', 'status', 'check_in', 'check_out', 'note')


@register
class LeaveTypeResource(Resource):
    module = 'hr'
    model, slug, noun, icon = LeaveType, 'leave-types', 'leave_type', 'fa-umbrella-beach'
    list_display = ('name', 'annual_days', 'is_paid', 'is_active')
    fields = ('name', 'annual_days', 'is_paid', 'is_active')


@register
class LeaveRequestResource(Base):
    model, slug, noun, icon = LeaveRequest, 'leave-requests', 'leave_request', 'fa-plane-departure'
    list_display = ('employee', 'leave_type', 'start_date', 'end_date', ('Jours', 'days'), 'status', 'reviewed_by')
    list_filter = ('status', 'leave_type')
    search_fields = ('employee__first_name', 'employee__last_name')
    select_related = ('employee', 'leave_type', 'reviewed_by')
    date_field = calendar_field = 'start_date'
    fields = ('employee', 'leave_type', 'start_date', 'end_date', 'reason')
    detail_fields = ('employee', 'leave_type', 'start_date', 'end_date', ('Jours ouvrables', 'days'), 'status',
                     'reviewed_by', 'reviewed_at', 'review_note', 'reason')
    can_delete = False
    actions = (
        Action('approve', 'Approuver', services.approve_leave, 'approve', lambda r: r.status == 'pending',
               fields=note_field(False), style='primary', icon='fa-check'),
        Action('reject', 'Refuser', services.reject_leave, 'reject', lambda r: r.status == 'pending',
               fields=note_field(True, 'Motif du refus'), style='danger', icon='fa-xmark'),
        Action('cancel', 'Annuler', services.cancel_leave, 'create', lambda r: r.status in ('pending', 'approved'),
               icon='fa-ban', confirm='La demande sera annulée.'),
    )

    def is_locked(self, obj):
        return obj.status != 'pending'

    def get_initial(self, request):
        employee = getattr(request.user, 'employee', None)
        return {'employee': employee.pk if employee else None, **super().get_initial(request)}

    def before_save(self, obj, user, creating):
        if creating and obj.employee.status == 'terminated':
            raise ValidationError({'employee': "Cet employé a quitté l'entreprise."})

    def after_save(self, obj, user, creating):
        if creating:
            services.request_created(obj, user)


@register
class ReviewResource(Base):
    model, slug, noun, icon = PerformanceReview, 'reviews', 'review', 'fa-star-half-stroke'
    list_display = ('employee', 'period_start', 'period_end', ('Moyenne', 'average'), 'status', 'reviewer')
    list_filter = ('status',)
    search_fields = ('employee__first_name', 'employee__last_name')
    select_related = ('employee', 'reviewer')
    fields = ('employee', 'reviewer', 'period_start', 'period_end', 'quality', 'delivery', 'teamwork', 'initiative',
              'strengths', 'improvements', 'goals')
    detail_fields = fields + (('Moyenne', 'average'), 'status', 'employee_comment')
    sensitive_module = True
    actions = (
        Action('submit', "Transmettre à l'employé", services.submit_review, 'update', lambda r: r.status == 'draft',
               style='primary', icon='fa-paper-plane'),
        Action('acknowledge', 'Accuser réception', services.acknowledge_review, 'view',
               lambda r: r.status == 'submitted',
               fields=lambda r: {'comment': forms.CharField(label='Commentaire', required=False,
                                                            widget=forms.Textarea)}, icon='fa-handshake'),
    )

    def scope(self, user, queryset):
        rows = super().scope(user, queryset)
        # The employee discovers the review once it has been submitted, not while it is drafted.
        return rows if user.allows('hr.manage_employee') else rows.exclude(employee__user=user, status='draft')

    def is_locked(self, obj):
        return obj.status != 'draft'


@register
class SalaryResource(Base):
    model, slug, noun, icon = SalaryRecord, 'salaries', 'salary', 'fa-money-check-dollar'
    list_display = ('employee', 'amount', 'currency', 'effective_from', 'reason')
    list_filter = ('currency',)
    search_fields = ('employee__first_name', 'employee__last_name')
    select_related = ('employee',)
    fields = ('employee', 'amount', 'currency', 'effective_from', 'reason')
    can_update = can_delete = False
    sensitive_module = True
    help_text = 'Chaque augmentation est une nouvelle ligne : les salaires passés ne sont pas modifiables.'

    def scope(self, user, queryset):
        if user.allows('hr.manage_employee') or user.allows('accounting.create_payroll'):
            return queryset
        return queryset.filter(employee__user=user)


@register
class LifecycleResource(Base):
    model, slug, noun, icon = LifecycleTask, 'lifecycle-tasks', 'lifecycle_task', 'fa-list-check'
    list_display = ('title', 'employee', 'kind', 'assignee', 'due_date', 'status')
    list_filter = ('kind', 'status')
    search_fields = ('title', 'employee__last_name')
    select_related = ('employee', 'assignee')
    fields = ('employee', 'kind', 'title', 'assignee', 'due_date')
    actions = (Action('complete', 'Marquer comme fait', services.complete_task, 'update',
                      lambda t: t.status == 'todo', style='primary', icon='fa-check'),)


@register
class HistoryResource(Base):
    model, slug, noun, icon = EmploymentHistory, 'history', 'history', 'fa-clock-rotate-left'
    list_display = ('created_at', 'employee', 'event', 'recorded_by')
    detail_fields = ('employee', 'event', 'created_at', 'recorded_by', 'changes')
    select_related = ('employee', 'recorded_by')
    can_create = can_update = can_delete = False
    in_menu = False
    sensitive_module = True
