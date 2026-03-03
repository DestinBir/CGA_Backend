from django.contrib import admin
from .models import HomePage, Testimonial, TeamMember, NewsletterSubscription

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
