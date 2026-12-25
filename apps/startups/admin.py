from django.contrib import admin

from .models import Cohort, Founder, FundingRound, MentoringSession, Startup, StartupKPI, StartupMilestone


class FounderInline(admin.TabularInline):
    model = Founder
    extra = 0


class KPIInline(admin.TabularInline):
    model = StartupKPI
    extra = 0


class FundingInline(admin.TabularInline):
    model = FundingRound
    extra = 0


@admin.register(Startup)
class StartupAdmin(admin.ModelAdmin):
    list_display = ('name', 'status', 'stage', 'health', 'relationship', 'cohort', 'manager')
    list_filter = ('status', 'stage', 'health', 'relationship', 'cohort')
    search_fields = ('name', 'sector', 'founders__full_name')
    prepopulated_fields = {'slug': ('name',)}
    inlines = [FounderInline, KPIInline, FundingInline]


@admin.register(Cohort)
class CohortAdmin(admin.ModelAdmin):
    list_display = ('name', 'program_type', 'start_date', 'end_date', 'is_active')


admin.site.register([StartupMilestone, MentoringSession])
