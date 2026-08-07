from django.contrib import admin

from .models import Proforma, ProformaItem


class ProformaItemInline(admin.TabularInline):
    model = ProformaItem
    extra = 0


@admin.register(Proforma)
class ProformaAdmin(admin.ModelAdmin):
    list_display = ['number', 'customer', 'status', 'date', 'total']
    list_filter = ['status', 'date']
    search_fields = ['number', 'customer__name', 'customer__company']
    inlines = [ProformaItemInline]
