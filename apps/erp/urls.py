from django.urls import path

from apps.notifications import views as notifications

from . import views

app_name = 'erp'
R = '<slug:module>/<slug:slug>/'

urlpatterns = [
    path('', views.hub, name='hub'),
    path('agenda/', views.agenda_view, name='agenda'),
    path('notifications/preferences/', notifications.preferences, name='notification_preferences'),
    path('notifications/push/save/', notifications.push_save, name='push_save'),
    path('notifications/push/forget/', notifications.push_forget, name='push_forget'),
    path('notifications/push/test/', notifications.push_test, name='push_test'),
    path('notifications/push/<int:pk>/remove/', notifications.push_remove, name='push_remove'),
    path(R, views.record_list, name='list'),
    path(R + 'new/', views.record_create, name='create'),
    path(R + 'board/', views.record_board, name='board'),
    path(R + 'calendar/', views.record_calendar, name='calendar'),
    path(R + 'export/<slug:fmt>/', views.record_export, name='export'),
    path(R + '<int:pk>/', views.record_detail, name='detail'),
    path(R + '<int:pk>/edit/', views.record_update, name='update'),
    path(R + '<int:pk>/delete/', views.record_delete, name='delete'),
    path(R + '<int:pk>/move/', views.record_move, name='move'),
    path(R + '<int:pk>/do/<slug:name>/', views.record_action, name='action'),
    path(R + '<int:pk>/file/<slug:field>/', views.record_file, name='file'),
]
