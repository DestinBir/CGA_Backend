from django.contrib import admin

from .models import InventoryItem, StockMovement


@admin.register(InventoryItem)
class InventoryItemAdmin(admin.ModelAdmin):
    list_display = ['name', 'category', 'sku', 'quantity', 'min_quantity', 'is_low', 'cost_price']
    list_filter = ['category']
    search_fields = ['name', 'sku']


@admin.register(StockMovement)
class StockMovementAdmin(admin.ModelAdmin):
    list_display = ['item', 'movement_type', 'quantity', 'reason', 'user', 'created_at']
    list_filter = ['movement_type', 'created_at']
    search_fields = ['item__name', 'reason']
