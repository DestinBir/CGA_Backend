from django.urls import path

from . import views

app_name = 'organization'
urlpatterns = [path('chart/', views.chart, name='chart')]
