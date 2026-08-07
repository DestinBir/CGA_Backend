from django.contrib import admin

from .models import Delivery


@admin.register(Delivery)
class DeliveryAdmin(admin.ModelAdmin):
    list_display = ['number', 'order', 'customer', 'deliverer', 'date', 'status', 'signature']
    list_filter = ['status', 'date']
    search_fields = ['number', 'order__number', 'customer__name', 'customer__company']
