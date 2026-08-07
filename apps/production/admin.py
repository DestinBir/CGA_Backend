from django.contrib import admin

from .models import ProductionStep


@admin.register(ProductionStep)
class ProductionStepAdmin(admin.ModelAdmin):
    list_display = ['order', 'step_type', 'status', 'operator', 'start_date', 'end_date']
    list_filter = ['step_type', 'status']
    search_fields = ['order__number', 'operator__username']
