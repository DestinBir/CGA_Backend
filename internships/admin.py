from django.contrib import admin

from .models import (
    Application, Certificate, CertificateVerification, Department, Evaluation,
    Intern, Internship, InternshipCategory, Mentor, Task, WeeklyReport,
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


@admin.register(InternshipCategory)
class InternshipCategoryAdmin(AuditAdminMixin, admin.ModelAdmin):
    list_display = ('name', 'is_active', 'created_at')
    list_filter = ('is_active',)
    search_fields = ('name', 'description')
    prepopulated_fields = {'slug': ('name',)}


class ApplicationInline(admin.TabularInline):
    model = Application
    extra = 0
    fields = ('full_name', 'email', 'status', 'created_at')
    readonly_fields = ('created_at',)
    can_delete = False

    def full_name(self, obj):
        return obj.full_name


@admin.register(Internship)
class InternshipAdmin(AuditAdminMixin, admin.ModelAdmin):
    list_display = ('title', 'category', 'department', 'status', 'deadline', 'available_positions', 'created_at')
    list_filter = ('status', 'work_mode', 'category', 'department', 'deadline')
    search_fields = ('title', 'description', 'required_skills', 'tags')
    autocomplete_fields = ('category', 'department', 'created_by', 'updated_by')
    prepopulated_fields = {'slug': ('title',)}
    date_hierarchy = 'created_at'
    inlines = [ApplicationInline]
    fieldsets = (
        ('Résumé', {'fields': ('title', 'slug', 'category', 'department', 'cover_image', 'status')}),
        ('Informations', {'fields': ('duration', 'location', 'work_mode', 'available_positions', 'deadline', 'published_at')}),
        ('Contenu', {'fields': ('description', 'responsibilities', 'requirements', 'benefits', 'required_skills', 'tags')}),
        ('Audit', {'fields': ('created_by', 'updated_by', 'created_at', 'updated_at')}),
    )
    readonly_fields = AuditAdminMixin.readonly_fields + ('published_at',)
    actions = ('publish', 'close')

    @admin.action(description='Publier les stages sélectionnés')
    def publish(self, request, queryset):
        queryset.update(status='published')

    @admin.action(description='Fermer les stages sélectionnés')
    def close(self, request, queryset):
        queryset.update(status='closed')


@admin.register(Application)
class ApplicationAdmin(AuditAdminMixin, admin.ModelAdmin):
    list_display = ('full_name', 'internship', 'email', 'status', 'created_at')
    list_filter = ('status', 'internship__department', 'created_at')
    search_fields = ('first_name', 'last_name', 'email', 'university', 'skills')
    autocomplete_fields = ('internship', 'applicant', 'created_by', 'updated_by')
    date_hierarchy = 'created_at'
    readonly_fields = AuditAdminMixin.readonly_fields
    fieldsets = (
        ('Candidature', {'fields': ('internship', 'applicant', 'status', 'internal_notes')}),
        ('Identité', {'fields': ('first_name', 'last_name', 'email', 'phone', 'country', 'city')}),
        ('Formation', {'fields': ('university', 'faculty', 'degree', 'graduation_year')}),
        ('Profil', {'fields': ('skills', 'experience', 'motivation', 'availability', 'github', 'linkedin', 'portfolio')}),
        ('Documents', {'fields': ('resume', 'cover_letter', 'transcript', 'additional_files', 'consent')}),
        ('Audit', {'fields': ('created_by', 'updated_by', 'created_at', 'updated_at')}),
    )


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
    list_display = ('full_name', 'internship', 'mentor', 'status', 'completion_percentage', 'is_public')
    list_filter = ('status', 'is_public', 'internship__department')
    search_fields = ('full_name', 'university', 'skills')
    autocomplete_fields = ('application', 'user', 'internship', 'mentor')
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
