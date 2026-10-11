from django import forms
from django.contrib import admin
from .models import (
    HomePage, Testimonial, TeamMember, NewsletterSubscription, Contact,
    Quote, SiteSettings, Partner, LegalPage, Technology, PortfolioProject,
    Newsletter, NewsletterLog, NewsletterUnsubscribe, JobApplication,
    JobListing,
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
    list_display = ['name', 'position', 'order', 'is_active']
    list_filter = ['is_active']
    search_fields = ['name', 'position']

@admin.register(NewsletterSubscription)
class NewsletterSubscriptionAdmin(admin.ModelAdmin):
    list_display = ['email', 'name', 'phone', 'source', 'status', 'subscribed_at', 'confirmed_at', 'unsubscribed_at']
    list_filter = ['status', 'source', 'subscribed_at']
    search_fields = ['email', 'name', 'phone']
    readonly_fields = ['token']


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


@admin.register(JobListing)
class JobListingAdmin(admin.ModelAdmin):
    list_display = ['title', 'category', 'department', 'status', 'location', 'deadline', 'application_count', 'published_at']
    list_filter = ['category', 'status', 'work_mode', 'experience_level', 'department', 'deadline']
    search_fields = ['title', 'description', 'required_skills', 'tags']
    prepopulated_fields = {'slug': ('title',)}
    date_hierarchy = 'published_at'
    fieldsets = (
        ('Annonce', {
            'fields': ('title', 'slug', 'category', 'department', 'cover_image', 'status')
        }),
        ('Informations', {
            'fields': ('duration', 'location', 'work_mode', 'available_positions', 'experience_level', 'deadline')
        }),
        ('Contenu', {
            'fields': ('short_description', 'description', 'responsibilities', 'requirements', 'benefits', 'required_skills', 'tags')
        }),
        ('Détails emploi', {
            'classes': ('collapse',),
            'fields': ('service_pole', 'team_size', 'reporting_to', 'salary_min', 'salary_max', 'salary_currency', 'is_remote')
        }),
        ('Contact & questions', {
            'classes': ('collapse',),
            'fields': ('contact_email', 'contact_person', 'questions')
        }),
    )
    actions = ['publish_listings', 'close_listings']

    @admin.action(description='Publier les annonces sélectionnées')
    def publish_listings(self, request, queryset):
        from django.utils import timezone
        queryset.filter(status='draft').update(status='published', published_at=timezone.now())

    @admin.action(description='Fermer les annonces sélectionnées')
    def close_listings(self, request, queryset):
        queryset.update(status='closed')


@admin.register(JobApplication)
class JobApplicationAdmin(admin.ModelAdmin):
    list_display = ['full_name', 'application_type', 'job', 'desired_position', 'service_pole', 'experience_level', 'status', 'created_at']
    list_filter = ['application_type', 'status', 'experience_level', 'service_pole', 'created_at']
    search_fields = ['full_name', 'email', 'phone', 'desired_position', 'cover_letter']
    readonly_fields = ['created_at', 'updated_at']
    date_hierarchy = 'created_at'
    fieldsets = (
        ('Candidat', {
            'fields': ('application_type', 'full_name', 'first_name', 'last_name', 'email', 'phone', 'photo')
        }),
        ('Informations académiques', {
            'fields': ('job', 'country', 'city', 'university', 'faculty', 'degree', 'graduation_year'),
            'classes': ('collapse',),
        }),
        ('Profil', {
            'fields': ('desired_position', 'service_pole', 'experience_level', 'availability_date', 'availability', 'skills', 'experience', 'portfolio_url', 'linkedin_url', 'github_url', 'cover_letter', 'cv', 'cover_letter_file', 'transcript', 'additional_files', 'consent')
        }),
        ('Suivi interne', {
            'fields': ('status', 'assigned_to', 'notes')
        }),
        ('Dates', {
            'fields': ('created_at', 'updated_at'),
            'classes': ('collapse',)
        }),
    )
    actions = ['mark_as_screening', 'mark_as_interview', 'mark_as_archived']

    def mark_as_screening(self, request, queryset):
        queryset.update(status='screening')
    mark_as_screening.short_description = "Marquer en présélection"

    def mark_as_interview(self, request, queryset):
        queryset.update(status='interview')
    mark_as_interview.short_description = "Marquer pour entretien"

    def mark_as_archived(self, request, queryset):
        queryset.update(status='archived')
    mark_as_archived.short_description = "Archiver"


@admin.register(SiteSettings)
class SiteSettingsAdmin(admin.ModelAdmin):
    list_display = ['id', 'clients_count', 'projects_completed', 'years_experience', 'is_active', 'updated_at', 'updated_by']
    list_filter = ['is_active', 'updated_at']
    readonly_fields = ['updated_at', 'updated_by']

    class Media:
        js = ()  # no extra JS needed

    def get_form(self, request, obj=None, **kwargs):
        form = super().get_form(request, obj, **kwargs)
        form.base_fields['smtp_password'].widget = forms.PasswordInput(
            attrs={'autocomplete': 'new-password', 'placeholder': '••••••••'},
            render_value=True,
        )
        return form
    
    fieldsets = (
        ('Statistiques', {
            'fields': ('clients_count', 'projects_completed', 'years_experience', 'team_members_count', 'services_count'),
            'description': 'Statistiques affichées sur le site web'
        }),
        ('Contact', {
            'fields': ('phone_number', 'email_address', 'address', 'working_hours'),
        }),
        ('Réseaux Sociaux', {
            'fields': ('facebook_url', 'twitter_url', 'linkedin_url', 'instagram_url', 'youtube_url', 'github_url'),
        }),
        ('Newsletter', {
            'fields': ('newsletter_description', 'newsletter_email'),
        }),
        ('Email SMTP', {
            'fields': (
                'smtp_host', 'smtp_port', 'smtp_username', 'smtp_password',
                'smtp_use_tls', 'smtp_use_ssl', 'smtp_timeout',
                'default_from_email', 'server_email', 'info_email',
            ),
        }),
        ('SEO', {
            'fields': ('meta_description', 'meta_keywords'),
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
    search_fields = ['name', 'description']
    list_editable = ['order', 'is_featured']


@admin.register(Technology)
class TechnologyAdmin(admin.ModelAdmin):
    list_display = ['name', 'category', 'icon_class', 'logo_url', 'order', 'is_active']
    list_filter = ['category', 'is_active']
    search_fields = ['name', 'logo_url']
    list_editable = ['order', 'is_active', 'category']


@admin.register(PortfolioProject)
class PortfolioProjectAdmin(admin.ModelAdmin):
    list_display = ['title', 'category', 'client_name', 'year', 'is_featured', 'is_active', 'order']
    list_filter = ['category', 'is_featured', 'is_active', 'year']
    search_fields = ['title', 'client_name', 'description']
    prepopulated_fields = {'slug': ('title',)}
    list_editable = ['is_featured', 'is_active', 'order']
    filter_horizontal = ['technologies', 'team_members']
    fieldsets = (
        ('Informations générales', {
            'fields': ('title', 'slug', 'category', 'year', 'client_name', 'url')
        }),
        ('Médias', {
            'fields': ('image',)
        }),
        ('Description', {
            'fields': ('description',)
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
    list_display = ['title', 'page_type', 'slug', 'is_active', 'updated_at', 'updated_by']
    list_filter = ['page_type', 'is_active', 'created_at']
    search_fields = ['title', 'content', 'company_name']
    prepopulated_fields = {'slug': ('title',)}
    readonly_fields = ['created_at', 'updated_at']
    
    fieldsets = (
        ('Informations générales', {
            'fields': ('title', 'slug', 'page_type', 'is_active')
        }),
        ('Contenu', {
            'fields': ('content',),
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


@admin.register(Newsletter)
class NewsletterAdmin(admin.ModelAdmin):
    list_display = ['title', 'status', 'recipient_count', 'sent_count', 'failed_count', 'sent_at', 'created_at']
    list_filter = ['status', 'created_at', 'sent_at']
    search_fields = ['title', 'subject', 'content_html']
    readonly_fields = ['created_at', 'updated_at', 'sent_at', 'sent_count', 'failed_count', 'recipient_count']
    
    fieldsets = (
        ('Informations', {
            'fields': ('title', 'subject', 'created_by', 'status')
        }),
        ('Contenu', {
            'fields': ('content_html',),
            'description': 'Le contenu supporte le HTML (l\'éditeur visuel peut être utilisé)'
        }),
        ('Programmation', {
            'fields': ('scheduled_at',),
        }),
        ('Statistiques', {
            'fields': ('recipient_count', 'sent_count', 'failed_count'),
            'classes': ('collapse',),
            'description': 'Stats mises à jour automatiquement lors de l\'envoi'
        }),
        ('Dates', {
            'fields': ('created_at', 'updated_at', 'sent_at'),
            'classes': ('collapse',)
        }),
    )
    
    actions = ['send_newsletter']
    
    def send_newsletter(self, request, queryset):
        """Action pour envoyer une newsletter"""
        from core.notifications import send_newsletter_to_subscribers
        
        for newsletter in queryset.filter(status__in=['draft', 'failed']):
            try:
                send_newsletter_to_subscribers(newsletter)
                self.message_user(request, f"Newsletter '{newsletter.title}' envoyée avec succès!")
            except Exception as e:
                self.message_user(request, f"Erreur lors de l'envoi: {str(e)}", level='error')
    
    send_newsletter.short_description = "Envoyer la newsletter sélectionnée"
    
    def save_model(self, request, obj, form, change):
        if not obj.created_by:
            obj.created_by = request.user
        obj.update_recipient_count()
        super().save_model(request, obj, form, change)


@admin.register(NewsletterLog)
class NewsletterLogAdmin(admin.ModelAdmin):
    list_display = ['email', 'newsletter', 'status', 'sent_at']
    list_filter = ['status', 'sent_at', 'newsletter']
    search_fields = ['email', 'newsletter__title']
    readonly_fields = ['newsletter', 'email', 'status', 'error_message', 'sent_at']
    
    def has_add_permission(self, request):
        # Les logs sont créés automatiquement, pas d'ajout manuel
        return False
    
    def has_delete_permission(self, request, obj=None):
        # Empêcher la suppression des logs
        return False


@admin.register(NewsletterUnsubscribe)
class NewsletterUnsubscribeAdmin(admin.ModelAdmin):
    list_display = ['email', 'created_at', 'reason']
    list_filter = ['created_at']
    search_fields = ['email', 'reason']
    readonly_fields = ['subscription', 'email', 'reason', 'created_at']

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
