from django.contrib import admin
from .models import (
    Expense,
    FinancialReport,
    Invoice,
    InvoiceLineItem,
    Payment,
    Proforma,
    ProformaLineItem,
)


class InvoiceLineItemInline(admin.TabularInline):
    model = InvoiceLineItem
    fields = ['libelle', 'quantity', 'unit_price', 'discount_percent', 'order', 'total']
    readonly_fields = ['total']
    extra = 1


class ProformaLineItemInline(admin.TabularInline):
    model = ProformaLineItem
    fields = ['libelle', 'quantity', 'unit_price', 'discount_percent', 'order', 'total']
    readonly_fields = ['total']
    extra = 1

@admin.register(Invoice)
class InvoiceAdmin(admin.ModelAdmin):
    list_display = ['invoice_number', 'client', 'subtotal', 'tax_rate', 'total_amount', 'status', 'issue_date', 'due_date']
    list_filter = ['status', 'issue_date']
    search_fields = ['invoice_number', 'client__name', 'line_items__libelle']
    date_hierarchy = 'issue_date'
    readonly_fields = ['created_at', 'updated_at']
    inlines = [InvoiceLineItemInline]


@admin.register(Proforma)
class ProformaAdmin(admin.ModelAdmin):
    list_display = ['proforma_number', 'client', 'subtotal', 'tax_rate', 'total_amount', 'status', 'issue_date', 'expiry_date']
    list_filter = ['status', 'issue_date', 'expiry_date']
    search_fields = ['proforma_number', 'client__name', 'line_items__libelle']
    date_hierarchy = 'issue_date'
    readonly_fields = ['created_at', 'updated_at']
    inlines = [ProformaLineItemInline]

@admin.register(Payment)
class PaymentAdmin(admin.ModelAdmin):
    list_display = ['client', 'amount', 'payment_method', 'payment_date', 'recorded_by']
    list_filter = ['payment_method', 'payment_date']
    search_fields = ['client__name', 'reference']
    date_hierarchy = 'payment_date'
    readonly_fields = ['created_at']

@admin.register(Expense)
class ExpenseAdmin(admin.ModelAdmin):
    list_display = ['description', 'category', 'amount', 'expense_date', 'project', 'recorded_by']
    list_filter = ['category', 'expense_date']
    search_fields = ['description', 'project__name']
    date_hierarchy = 'expense_date'
    readonly_fields = ['created_at']

@admin.register(FinancialReport)
class FinancialReportAdmin(admin.ModelAdmin):
    list_display = ['month', 'total_revenue', 'total_expenses', 'net_profit', 'generated_by']
    list_filter = ['month']
    date_hierarchy = 'month'
    readonly_fields = ['created_at']
