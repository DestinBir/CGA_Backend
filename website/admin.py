from django.contrib import admin
from .models import HomePage, Testimonial, TeamMember, NewsletterSubscription, Contact, Quote

@admin.register(HomePage)
class HomePageAdmin(admin.ModelAdmin):
    list_display = ['id', 'is_active', 'updated_at']
    
@admin.register(Testimonial)
class TestimonialAdmin(admin.ModelAdmin):
    list_display = ['client_name', 'client_company', 'rating', 'is_featured', 'created_at']
    list_filter = ['is_featured', 'rating']
    search_fields = ['client_name', 'client_company']

@admin.register(TeamMember)
class TeamMemberAdmin(admin.ModelAdmin):
    list_display = ['name', 'position_fr', 'order', 'is_active']
    list_filter = ['is_active']
    search_fields = ['name', 'position_fr']

@admin.register(NewsletterSubscription)
class NewsletterSubscriptionAdmin(admin.ModelAdmin):
    list_display = ['email', 'name', 'subscribed_at', 'is_active']
    list_filter = ['is_active', 'subscribed_at']
    search_fields = ['email', 'name']


@admin.register(Contact)
class ContactAdmin(admin.ModelAdmin):
    list_display = ['name', 'email', 'subject', 'status', 'priority', 'assigned_to', 'created_at']
    list_filter = ['status', 'priority', 'created_at']
    search_fields = ['name', 'email', 'subject', 'message']
    readonly_fields = ['created_at', 'updated_at']
    fieldsets = (
        ('Informations de Contact', {
            'fields': ('name', 'email', 'phone', 'subject', 'message')
        }),
        ('Gestion', {
            'fields': ('status', 'priority', 'assigned_to', 'notes')
        }),
        ('Dates', {
            'fields': ('created_at', 'updated_at', 'resolved_at'),
            'classes': ('collapse',)
        }),
    )
    actions = ['mark_as_resolved', 'mark_as_in_progress']
    
    def mark_as_resolved(self, request, queryset):
        queryset.update(status='resolved')
    mark_as_resolved.short_description = "Marquer comme résolu"
    
    def mark_as_in_progress(self, request, queryset):
        queryset.update(status='in_progress')
    mark_as_in_progress.short_description = "Marquer comme en cours"


@admin.register(Quote)
class QuoteAdmin(admin.ModelAdmin):
    list_display = ['company_name', 'contact_name', 'project_title', 'status', 'estimated_price', 'created_at']
    list_filter = ['status', 'created_at', 'service']
    search_fields = ['company_name', 'contact_name', 'project_title', 'email']
    readonly_fields = ['created_at', 'updated_at']
    fieldsets = (
        ('Informations Client', {
            'fields': ('company_name', 'contact_name', 'email', 'phone')
        }),
        ('Informations Projet', {
            'fields': ('service', 'project_title', 'project_description', 'budget_range', 'deadline', 'requirements', 'attachments')
        }),
        ('Gestion', {
            'fields': ('status', 'assigned_to', 'estimated_price', 'quote_document', 'notes', 'valid_until')
        }),
        ('Dates', {
            'fields': ('created_at', 'updated_at', 'sent_at'),
            'classes': ('collapse',)
        }),
    )
    actions = ['mark_as_sent', 'mark_as_accepted']
    
    def mark_as_sent(self, request, queryset):
        from django.utils import timezone
        queryset.update(status='sent', sent_at=timezone.now())
    mark_as_sent.short_description = "Marquer comme envoyé"
    
    def mark_as_accepted(self, request, queryset):
        queryset.update(status='accepted')
    mark_as_accepted.short_description = "Marquer comme accepté"
