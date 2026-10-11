from django.contrib import admin

from website.models import JobApplication

from .models import (
    Certificate, CertificateVerification, Department, Evaluation,
    Intern, Mentor, Task, WeeklyReport,
)


class AuditAdminMixin:
    readonly_fields = ('created_at', 'updated_at')

    def save_model(self, request, obj, form, change):
        if not change and not obj.created_by_id:
            obj.created_by = request.user
        obj.updated_by = request.user
        super().save_model(request, obj, form, change)


@admin.register(Department)
class DepartmentAdmin(AuditAdminMixin, admin.ModelAdmin):
    list_display = ('name', 'is_active', 'created_at')
    list_filter = ('is_active',)
    search_fields = ('name', 'description')
    prepopulated_fields = {'slug': ('name',)}


@admin.register(Mentor)
class MentorAdmin(AuditAdminMixin, admin.ModelAdmin):
    list_display = ('user', 'department', 'title', 'is_active')
    list_filter = ('is_active', 'department')
    search_fields = ('user__username', 'user__first_name', 'user__last_name', 'expertise')
    autocomplete_fields = ('user', 'department')


class WeeklyReportInline(admin.TabularInline):
    model = WeeklyReport
    extra = 0
    fields = ('week_start', 'week_end', 'attendance_days', 'submitted_at')


class TaskInline(admin.TabularInline):
    model = Task
    extra = 0
    fields = ('title', 'status', 'due_date', 'completed_at')


@admin.register(Intern)
class InternAdmin(AuditAdminMixin, admin.ModelAdmin):
    list_display = ('full_name', 'job', 'mentor', 'status', 'completion_percentage', 'is_public')
    list_filter = ('status', 'is_public', 'job__department')
    search_fields = ('full_name', 'university', 'skills')
    autocomplete_fields = ('application', 'user', 'job', 'mentor')
    prepopulated_fields = {'slug': ('full_name',)}
    inlines = [WeeklyReportInline, TaskInline]
    date_hierarchy = 'created_at'


@admin.register(WeeklyReport)
class WeeklyReportAdmin(AuditAdminMixin, admin.ModelAdmin):
    list_display = ('intern', 'week_start', 'week_end', 'attendance_days', 'submitted_at')
    list_filter = ('week_start', 'submitted_at')
    search_fields = ('intern__full_name', 'summary')
    autocomplete_fields = ('intern',)
    date_hierarchy = 'week_start'


@admin.register(Task)
class TaskAdmin(AuditAdminMixin, admin.ModelAdmin):
    list_display = ('title', 'intern', 'status', 'due_date', 'completed_at')
    list_filter = ('status', 'due_date')
    search_fields = ('title', 'description', 'intern__full_name')
    autocomplete_fields = ('intern',)


@admin.register(Evaluation)
class EvaluationAdmin(AuditAdminMixin, admin.ModelAdmin):
    list_display = ('title', 'intern', 'mentor', 'average_score', 'is_final', 'created_at')
    list_filter = ('is_final', 'created_at')
    search_fields = ('intern__full_name', 'feedback', 'recommendation')
    autocomplete_fields = ('intern', 'mentor')


@admin.register(Certificate)
class CertificateAdmin(AuditAdminMixin, admin.ModelAdmin):
    list_display = ('certificate_number', 'intern', 'status', 'issue_date', 'uuid')
    list_filter = ('status', 'issue_date')
    search_fields = ('certificate_number', 'uuid', 'intern__full_name')
    autocomplete_fields = ('intern',)
    readonly_fields = AuditAdminMixin.readonly_fields + ('uuid', 'certificate_number')
    date_hierarchy = 'issue_date'


@admin.register(CertificateVerification)
class CertificateVerificationAdmin(AuditAdminMixin, admin.ModelAdmin):
    list_display = ('query', 'certificate', 'is_valid', 'ip_address', 'created_at')
    list_filter = ('is_valid', 'created_at')
    search_fields = ('query', 'certificate__certificate_number')
    autocomplete_fields = ('certificate',)
    readonly_fields = AuditAdminMixin.readonly_fields
