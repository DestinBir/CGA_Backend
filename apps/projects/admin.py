from django.contrib import admin
from .models import Project, ProjectMilestone, ProjectDocument

@admin.register(Project)
class ProjectAdmin(admin.ModelAdmin):
    list_display = ['project_code', 'name', 'client', 'budget', 'currency', 'billing_model', 'progress_percent', 'status', 'priority', 'deadline', 'created_at']
    list_filter = ['status', 'priority', 'billing_model', 'currency', 'service']
    search_fields = ['project_code', 'name', 'client__name', 'description', 'contract_reference']
    date_hierarchy = 'created_at'
    filter_horizontal = ['team_members']
    readonly_fields = ['created_at', 'updated_at']
    
    fieldsets = (
        ('Informations de base', {
            'fields': ('project_code', 'name', 'client', 'service', 'description')
        }),
        ('Finance', {
            'fields': ('budget', 'currency', 'billing_model', 'contract_reference', 'total_expenses')
        }),
        ('Statut & Priorité', {
            'fields': ('status', 'priority', 'progress_percent')
        }),
        ('Dates', {
            'fields': ('start_date', 'deadline', 'completion_date')
        }),
        ('Équipe', {
            'fields': ('project_manager', 'team_members')
        }),
        ('Notes', {
            'fields': ('notes',)
        }),
        ('Timestamps', {
            'fields': ('created_at', 'updated_at'),
            'classes': ('collapse',)
        }),
    )

@admin.register(ProjectMilestone)
class ProjectMilestoneAdmin(admin.ModelAdmin):
    list_display = ['title', 'project', 'due_date', 'completed', 'completed_date']
    list_filter = ['completed', 'due_date']
    search_fields = ['title', 'project__name']

@admin.register(ProjectDocument)
class ProjectDocumentAdmin(admin.ModelAdmin):
    list_display = ['title', 'project', 'uploaded_at', 'uploaded_by']
    list_filter = ['uploaded_at']
    search_fields = ['title', 'project__name']
