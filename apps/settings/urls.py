from django.urls import path

from . import views

app_name = 'settings'

urlpatterns = [
    path('', views.company_settings_view, name='company'),
    path('roles/', views.roles_list, name='roles'),
    path('roles/new/', views.role_create, name='role_create'),
    path('roles/<int:pk>/', views.role_update, name='role_update'),
    path('roles/<int:pk>/delete/', views.role_delete, name='role_delete'),
]
