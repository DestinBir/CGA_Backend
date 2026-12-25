from django.contrib import admin
from .models import Client, ClientDocument

@admin.register(Client)
class ClientAdmin(admin.ModelAdmin):
    list_display = ['customer_code', 'name', 'client_type', 'industry', 'source', 'email', 'phone', 'city', 'status', 'created_at']
    list_filter = ['client_type', 'industry', 'source', 'status', 'city', 'country']
    search_fields = ['customer_code', 'name', 'email', 'phone', 'contact_person', 'tax_identification_number']
    date_hierarchy = 'created_at'
    readonly_fields = ['created_at', 'updated_at']
    
    fieldsets = (
        ('Informations de base', {
            'fields': ('customer_code', 'name', 'client_type', 'industry', 'source', 'tax_identification_number', 'email', 'phone', 'status')
        }),
        ('Adresse', {
            'fields': ('address', 'city', 'country', 'website')
        }),
        ('Contact', {
            'fields': ('contact_person', 'contact_position')
        }),
        ('Notes', {
            'fields': ('notes', 'created_by')
        }),
        ('Timestamps', {
            'fields': ('created_at', 'updated_at'),
            'classes': ('collapse',)
        }),
    )

@admin.register(ClientDocument)
class ClientDocumentAdmin(admin.ModelAdmin):
    list_display = ['title', 'client', 'uploaded_at', 'uploaded_by']
    list_filter = ['uploaded_at']
    search_fields = ['title', 'client__name']
    date_hierarchy = 'uploaded_at'
