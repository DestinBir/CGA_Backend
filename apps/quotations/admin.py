from django.contrib import admin

from .models import Quotation, QuotationFile, QuotationItem


class QuotationItemInline(admin.TabularInline):
    model = QuotationItem
    extra = 0


class QuotationFileInline(admin.TabularInline):
    model = QuotationFile
    extra = 0


@admin.register(Quotation)
class QuotationAdmin(admin.ModelAdmin):
    list_display = ['number', 'customer', 'status', 'date', 'total']
    list_filter = ['status', 'date']
    search_fields = ['number', 'customer__name', 'customer__company']
    inlines = [QuotationItemInline, QuotationFileInline]
