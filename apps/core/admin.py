from django.contrib import admin

from .models import AuditLog, Permission, Role


@admin.register(Role)
class RoleAdmin(admin.ModelAdmin):
    list_display = ['name', 'code', 'is_system']
    search_fields = ['name', 'code']
    filter_horizontal = ['permissions']


@admin.register(Permission)
class PermissionAdmin(admin.ModelAdmin):
    list_display = ['name', 'code', 'module', 'action']
    list_filter = ['module', 'action']
    search_fields = ['name', 'code']


@admin.register(AuditLog)
class AuditLogAdmin(admin.ModelAdmin):
    list_display = ['user', 'action', 'model_name', 'message', 'created_at']
    list_filter = ['action', 'model_name']
    search_fields = ['user__username', 'message']
