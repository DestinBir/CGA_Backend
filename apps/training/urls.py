from django.urls import path

from . import views

app_name = 'training'
urlpatterns = [
    path('training/', views.program_list, name='list'),
    path('training/<slug:slug>/', views.program_detail, name='program'),
    path('certificates/', views.verify, name='verify'),
    path('certificates/<str:number>/', views.verify, name='verify_number'),
]
