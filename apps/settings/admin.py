from django.contrib import admin

from .models import CompanySettings, NumberSequence


@admin.register(CompanySettings)
class CompanySettingsAdmin(admin.ModelAdmin):
    list_display = ['company_name', 'currency', 'tva_rate', 'phone']


@admin.register(NumberSequence)
class NumberSequenceAdmin(admin.ModelAdmin):
    list_display = ['key', 'prefix', 'value']
