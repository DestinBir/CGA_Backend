from django.contrib import admin

from .models import Payment


@admin.register(Payment)
class PaymentAdmin(admin.ModelAdmin):
    list_display = ['number', 'invoice', 'customer', 'method', 'amount', 'date', 'received_by']
    list_filter = ['method', 'date']
    search_fields = ['number', 'invoice__number', 'customer__name', 'customer__company']
