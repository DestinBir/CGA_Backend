from django.urls import path

from . import views

app_name = 'production'

urlpatterns = [
    path('', views.production_board, name='board'),
    path('order/<int:order_id>/', views.order_production, name='order'),
    path('order/<int:order_id>/step/new/', views.step_create, name='step_create'),
    path('step/<int:pk>/edit/', views.step_update, name='step_update'),
    path('step/<int:pk>/start/', views.step_start, name='step_start'),
    path('step/<int:pk>/finish/', views.step_finish, name='step_finish'),
]
