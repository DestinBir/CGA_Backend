from django.urls import path

from . import views

app_name = 'reporting'
urlpatterns = [
    path('', views.index, name='index'),
    path('<slug:slug>/', views.detail, name='detail'),
    path('<slug:slug>/export/<slug:fmt>/', views.export, name='export'),
]
