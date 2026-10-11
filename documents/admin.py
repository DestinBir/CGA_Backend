from django.contrib import admin

from .models import Document


@admin.register(Document)
class DocumentAdmin(admin.ModelAdmin):
    list_display = ('title', 'category', 'client', 'project', 'uploaded_by', 'uploaded_at', 'is_archived')
    list_filter = ('category', 'is_archived', 'uploaded_at')
    search_fields = ('title', 'description', 'tags', 'client__name', 'project__name')
    list_select_related = ('client', 'project', 'uploaded_by')
    readonly_fields = ('uploaded_at', 'updated_at', 'archived_at')
    autocomplete_fields = ('client', 'project')
