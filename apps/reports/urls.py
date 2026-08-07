from django.urls import path

from . import views

app_name = 'reports'

urlpatterns = [
    path('', views.reports_index, name='index'),
    path('<str:report>/csv/', views.report_csv, name='csv'),
    path('<str:report>/pdf/', views.report_pdf, name='pdf'),
]
