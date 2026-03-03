from django.contrib import admin
from .models import PredictionModel, AIAnalysis, RiskAlert

@admin.register(PredictionModel)
class PredictionModelAdmin(admin.ModelAdmin):
    list_display = ['name', 'model_type', 'version', 'accuracy', 'is_active', 'last_trained']
    list_filter = ['model_type', 'is_active']
    search_fields = ['name', 'description']

@admin.register(AIAnalysis)
class AIAnalysisAdmin(admin.ModelAdmin):
    list_display = ['model', 'target_type', 'target_id', 'confidence', 'created_at']
    list_filter = ['model', 'target_type', 'created_at']
    date_hierarchy = 'created_at'

@admin.register(RiskAlert)
class RiskAlertAdmin(admin.ModelAdmin):
    list_display = ['title', 'severity', 'risk_score', 'is_resolved', 'created_at']
    list_filter = ['severity', 'is_resolved', 'created_at']
    search_fields = ['title', 'description']
    date_hierarchy = 'created_at'
