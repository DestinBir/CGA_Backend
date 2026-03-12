from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from .models import User

@admin.register(User)
class UserAdmin(BaseUserAdmin):
    list_display = ['username', 'email', 'first_name', 'last_name', 'role', 'is_core_team', 'is_staff', 'display_order']
    list_filter = ['role', 'is_core_team', 'is_staff', 'is_superuser', 'is_active']
    list_editable = ['display_order', 'is_core_team']
    fieldsets = BaseUserAdmin.fieldsets + (
        ('Informations CGA', {'fields': ('role', 'phone', 'avatar')}),
        ('Équipe Principale / Portfolio', {
            'fields': (
                'is_core_team', 'slug', 'display_order',
                'position_fr', 'position_en',
                'bio_fr', 'bio_en',
                'portfolio_bio_fr', 'portfolio_bio_en',
                'skills', 'website_url',
            ),
            'description': 'Cochez "Membre de l\'équipe principale" pour afficher cet utilisateur sur la page À Propos et générer sa page portfolio.'
        }),
        ('Réseaux Sociaux', {'fields': ('linkedin', 'instagram', 'facebook', 'twitter', 'github')}),
    )
    add_fieldsets = BaseUserAdmin.add_fieldsets + (
        ('Informations CGA', {'fields': ('role', 'phone', 'first_name', 'last_name', 'email')}),
    )
    search_fields = ['username', 'email', 'first_name', 'last_name']
    ordering = ['display_order', '-date_joined']
    readonly_fields = ['slug']

