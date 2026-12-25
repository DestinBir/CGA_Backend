from django.contrib import admin
from .models import (
    Expense,
    FinancialReport,
    Invoice,
    InvoiceLineItem,
    Payment,
    Proforma,
    ProformaLineItem,
    Award,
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
    list_display = ['invoice_number', 'client', 'subtotal', 'tax_rate', 'total_amount', 'revenue_account_code', 'status', 'issue_date', 'due_date']
    list_filter = ['status', 'accounting_standard', 'revenue_account_code', 'issue_date']
    search_fields = ['invoice_number', 'client__name', 'line_items__libelle']
    date_hierarchy = 'issue_date'
    readonly_fields = ['created_at', 'updated_at']
    inlines = [InvoiceLineItemInline]


@admin.register(Proforma)
class ProformaAdmin(admin.ModelAdmin):
    list_display = ['proforma_number', 'client', 'subtotal', 'tax_rate', 'total_amount', 'revenue_account_code', 'status', 'issue_date', 'expiry_date']
    list_filter = ['status', 'accounting_standard', 'revenue_account_code', 'issue_date', 'expiry_date']
    search_fields = ['proforma_number', 'client__name', 'line_items__libelle']
    date_hierarchy = 'issue_date'
    readonly_fields = ['created_at', 'updated_at']
    inlines = [ProformaLineItemInline]

@admin.register(Payment)
class PaymentAdmin(admin.ModelAdmin):
    list_display = ['client', 'amount', 'payment_method', 'debit_account_code', 'credit_account_code', 'payment_date', 'recorded_by']
    list_filter = ['payment_method', 'accounting_standard', 'debit_account_code', 'payment_date']
    search_fields = ['client__name', 'reference']
    date_hierarchy = 'payment_date'
    readonly_fields = ['created_at']

@admin.register(Expense)
class ExpenseAdmin(admin.ModelAdmin):
    list_display = ['description', 'category', 'ohada_account_code', 'amount', 'expense_date', 'project', 'recorded_by']
    list_filter = ['category', 'accounting_standard', 'ohada_account_code', 'expense_date']
    search_fields = ['description', 'project__name']
    date_hierarchy = 'expense_date'
    readonly_fields = ['created_at']

@admin.register(FinancialReport)
class FinancialReportAdmin(admin.ModelAdmin):
    list_display = ['month', 'accounting_standard', 'total_revenue', 'total_expenses', 'net_profit', 'generated_by']
    list_filter = ['accounting_standard', 'month']
    date_hierarchy = 'month'
    readonly_fields = ['created_at']


@admin.register(Award)
class AwardAdmin(admin.ModelAdmin):
    list_display = ['title', 'organization', 'award_date', 'amount', 'category', 'is_public', 'created_at']
    list_filter = ['is_public', 'award_date', 'category']
    search_fields = ['title', 'organization', 'description']
    date_hierarchy = 'award_date'
    readonly_fields = ['created_at']
