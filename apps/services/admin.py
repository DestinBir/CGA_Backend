from django.contrib import admin
from .models import Service, ServiceFeature, ServiceCarousel

class ServiceFeatureInline(admin.TabularInline):
    model = ServiceFeature
    extra = 1

class ServiceCarouselInline(admin.TabularInline):
    model = ServiceCarousel
    extra = 1
    fields = ['image', 'title', 'order', 'is_active']

@admin.register(Service)
class ServiceAdmin(admin.ModelAdmin):
    list_display = ['name', 'category', 'base_price', 'is_active', 'order']
    list_filter = ['category', 'is_active']
    search_fields = ['name', 'description']
    prepopulated_fields = {'slug': ('name',)}
    inlines = [ServiceFeatureInline, ServiceCarouselInline]
    
    fieldsets = (
        ('Informations de base', {
            'fields': ('name', 'slug', 'category')
        }),
        ('Description', {
            'fields': ('description',)
        }),
        ('Visuel', {
            'fields': ('icon', 'image')
        }),
        ('Prix & Ordre', {
            'fields': ('base_price', 'order', 'is_active')
        }),
    )
