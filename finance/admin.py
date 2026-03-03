from django.contrib import admin
from .models import Invoice, Payment, Expense, FinancialReport

@admin.register(Invoice)
class InvoiceAdmin(admin.ModelAdmin):
    list_display = ['invoice_number', 'client', 'amount', 'status', 'issue_date', 'due_date']
    list_filter = ['status', 'issue_date']
    search_fields = ['invoice_number', 'client__name']
    date_hierarchy = 'issue_date'
    readonly_fields = ['created_at', 'updated_at']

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
