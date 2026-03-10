from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from .models import User

@admin.register(User)
class UserAdmin(BaseUserAdmin):
    list_display = ['username', 'email', 'first_name', 'last_name', 'role', 'is_core_team', 'is_staff', 'date_joined']
    list_filter = ['role', 'is_core_team', 'is_staff', 'is_superuser', 'is_active']
    fieldsets = BaseUserAdmin.fieldsets + (
        ('Informations CGA', {'fields': ('role', 'phone', 'avatar')}),
        ('Équipe Principale', {
            'fields': ('is_core_team', 'display_order', 'position_fr', 'position_en', 'bio_fr', 'bio_en'),
            'description': 'Cochez "Membre de l\'équipe principale" pour afficher cet utilisateur sur la page À Propos du site web'
        }),
        ('Réseaux Sociaux', {'fields': ('linkedin', 'instagram', 'facebook', 'twitter', 'github')}),
    )
    add_fieldsets = BaseUserAdmin.add_fieldsets + (
        ('Informations CGA', {'fields': ('role', 'phone')}),
    )
    search_fields = ['username', 'email', 'first_name', 'last_name']
    ordering = ['-date_joined']

