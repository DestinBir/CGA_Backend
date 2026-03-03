from django.contrib import admin
from .models import Service, ServiceFeature

class ServiceFeatureInline(admin.TabularInline):
    model = ServiceFeature
    extra = 1

@admin.register(Service)
class ServiceAdmin(admin.ModelAdmin):
    list_display = ['name_fr', 'category', 'base_price', 'is_active', 'order']
    list_filter = ['category', 'is_active']
    search_fields = ['name_fr', 'name_en', 'description_fr']
    prepopulated_fields = {'slug': ('name_fr',)}
    inlines = [ServiceFeatureInline]
    
    fieldsets = (
        ('Informations de base', {
            'fields': ('name_fr', 'name_en', 'slug', 'category')
        }),
        ('Description', {
            'fields': ('description_fr', 'description_en')
        }),
        ('Visuel', {
            'fields': ('icon', 'image')
        }),
        ('Prix & Ordre', {
            'fields': ('base_price', 'order', 'is_active')
        }),
    )
