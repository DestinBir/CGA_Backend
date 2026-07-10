"""
AI Engine app URL configuration
"""

from django.urls import path
from . import views

app_name = 'ai_engine'

urlpatterns = [
    # Prediction Models
    path('models/', views.PredictionModelListView.as_view(), name='model_list'),
    path('models/create/', views.PredictionModelCreateView.as_view(), name='model_create'),
    path('models/<int:pk>/', views.PredictionModelDetailView.as_view(), name='model_detail'),
    path('models/<int:pk>/edit/', views.PredictionModelUpdateView.as_view(), name='model_edit'),
    path('models/<int:pk>/delete/', views.PredictionModelDeleteView.as_view(), name='model_delete'),

    # Risk Alerts
    path('alerts/', views.RiskAlertListView.as_view(), name='alert_list'),
    path('alerts/<int:pk>/', views.RiskAlertDetailView.as_view(), name='alert_detail'),
    path('alerts/<int:pk>/resolve/', views.RiskAlertResolveView.as_view(), name='alert_resolve'),
]
