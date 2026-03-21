from django.contrib import admin
from .models import (
    HomePage, Testimonial, TeamMember, NewsletterSubscription, Contact,
    Quote, SiteSettings, Partner, LegalPage, Technology, PortfolioProject,
)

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
    list_display = ['email', 'name', 'phone', 'source', 'subscribed_at', 'is_active']
    list_filter = ['is_active', 'source', 'subscribed_at']
    search_fields = ['email', 'name', 'phone']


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


@admin.register(SiteSettings)
class SiteSettingsAdmin(admin.ModelAdmin):
    list_display = ['id', 'clients_count', 'projects_completed', 'years_experience', 'is_active', 'updated_at', 'updated_by']
    list_filter = ['is_active', 'updated_at']
    readonly_fields = ['updated_at', 'updated_by']
    
    fieldsets = (
        ('Statistiques', {
            'fields': ('clients_count', 'projects_completed', 'years_experience', 'team_members_count', 'services_count'),
            'description': 'Statistiques affichées sur le site web'
        }),
        ('Contact', {
            'fields': ('phone_number', 'email_address', 'address_fr', 'address_en', 'working_hours_fr', 'working_hours_en'),
        }),
        ('Réseaux Sociaux', {
            'fields': ('facebook_url', 'twitter_url', 'linkedin_url', 'instagram_url', 'youtube_url', 'github_url'),
        }),
        ('Newsletter', {
            'fields': ('newsletter_description_fr', 'newsletter_description_en'),
        }),
        ('SEO', {
            'fields': ('meta_description_fr', 'meta_description_en', 'meta_keywords'),
        }),
        ('Gestion', {
            'fields': ('is_active', 'updated_at', 'updated_by'),
        }),
    )
    
    def save_model(self, request, obj, form, change):
        obj.updated_by = request.user
        super().save_model(request, obj, form, change)
    
    def has_add_permission(self, request):
        # Limite à une seule instance
        return not SiteSettings.objects.exists()


@admin.register(Partner)
class PartnerAdmin(admin.ModelAdmin):
    list_display = ['name', 'order', 'is_featured', 'created_at']
    list_filter = ['is_featured', 'created_at']
    search_fields = ['name', 'description_fr', 'description_en']
    list_editable = ['order', 'is_featured']


@admin.register(Technology)
class TechnologyAdmin(admin.ModelAdmin):
    list_display = ['name', 'category', 'icon_class', 'order', 'is_active']
    list_filter = ['category', 'is_active']
    search_fields = ['name']
    list_editable = ['order', 'is_active', 'category']


@admin.register(PortfolioProject)
class PortfolioProjectAdmin(admin.ModelAdmin):
    list_display = ['title_fr', 'category', 'client_name', 'year', 'is_featured', 'is_active', 'order']
    list_filter = ['category', 'is_featured', 'is_active', 'year']
    search_fields = ['title_fr', 'title_en', 'client_name', 'description_fr']
    prepopulated_fields = {'slug': ('title_fr',)}
    list_editable = ['is_featured', 'is_active', 'order']
    filter_horizontal = ['technologies', 'team_members']
    fieldsets = (
        ('Informations générales', {
            'fields': ('title_fr', 'title_en', 'slug', 'category', 'year', 'client_name', 'url')
        }),
        ('Médias', {
            'fields': ('image',)
        }),
        ('Description', {
            'fields': ('description_fr', 'description_en')
        }),
        ('Relations', {
            'fields': ('service', 'technologies', 'team_members')
        }),
        ('Affichage', {
            'fields': ('is_featured', 'order', 'is_active')
        }),
    )


@admin.register(LegalPage)
class LegalPageAdmin(admin.ModelAdmin):
    list_display = ['title_fr', 'page_type', 'slug', 'is_active', 'updated_at', 'updated_by']
    list_filter = ['page_type', 'is_active', 'created_at']
    search_fields = ['title_fr', 'title_en', 'content_fr', 'content_en', 'company_name']
    prepopulated_fields = {'slug': ('title_fr',)}
    readonly_fields = ['created_at', 'updated_at']
    
    fieldsets = (
        ('Informations générales', {
            'fields': ('title_fr', 'title_en', 'slug', 'page_type', 'is_active')
        }),
        ('Contenu', {
            'fields': ('content_fr', 'content_en'),
            'description': 'Le contenu supporte le HTML'
        }),
        ('Informations société (optionnel)', {
            'fields': ('company_name', 'company_form', 'registration_number', 'headquarters_address', 'share_capital', 'legal_representative'),
            'classes': ('collapse',)
        }),
        ('Meta', {
            'fields': ('created_at', 'updated_at', 'updated_by'),
            'classes': ('collapse',)
        }),
    )
    
    def save_model(self, request, obj, form, change):
        obj.updated_by = request.user
        super().save_model(request, obj, form, change)
