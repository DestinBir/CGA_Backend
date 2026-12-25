from django.urls import path

from . import views

app_name = 'access'

urlpatterns = [
    path('users/', views.users, name='users'),
    path('users/<int:pk>/', views.user_detail, name='user'),
    path('users/<int:pk>/records/', views.rule_records, name='rule_records'),
    path('users/<int:pk>/do/<slug:name>/', views.user_action, name='user_action'),
    path('roles/', views.roles, name='roles'),
    path('roles/new/', views.role_edit, name='role_create'),
    path('roles/<int:pk>/', views.role_detail, name='role'),
    path('roles/<int:pk>/edit/', views.role_edit, name='role_edit'),
    path('roles/<int:pk>/do/<slug:name>/', views.role_action, name='role_action'),
    path('matrix/', views.matrix, name='matrix'),
    path('me/', views.me, name='me'),
    path('me/two-factor/<slug:name>/', views.two_factor, name='two_factor'),
]
