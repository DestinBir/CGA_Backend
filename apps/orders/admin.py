from django.contrib import admin

from .models import Order, OrderFile, OrderItem


class OrderItemInline(admin.TabularInline):
    model = OrderItem
    extra = 0


class OrderFileInline(admin.TabularInline):
    model = OrderFile
    extra = 0


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = ['number', 'customer', 'status', 'priority', 'date', 'total']
    list_filter = ['status', 'priority', 'date']
    search_fields = ['number', 'customer__name', 'customer__company']
    inlines = [OrderItemInline, OrderFileInline]
