from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from .models import User


@admin.register(User)
class CustomUserAdmin(UserAdmin):
    list_display = ['username', 'email', 'first_name', 'last_name', 'phone', 'is_active', 'is_staff']
    fieldsets = UserAdmin.fieldsets + (
        ('JPS', {'fields': ('phone', 'avatar', 'roles', 'must_change_password')}),
    )
    add_fieldsets = UserAdmin.add_fieldsets + (
        ('JPS', {'fields': ('phone', 'roles')}),
    )
