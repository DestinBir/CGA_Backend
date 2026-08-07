from django.contrib import admin

from .models import Invoice, InvoiceItem


class InvoiceItemInline(admin.TabularInline):
    model = InvoiceItem
    extra = 0


@admin.register(Invoice)
class InvoiceAdmin(admin.ModelAdmin):
    list_display = ['number', 'customer', 'status', 'issue_date', 'total', 'balance']
    list_filter = ['status', 'issue_date']
    search_fields = ['number', 'customer__name', 'customer__company']
    inlines = [InvoiceItemInline]
