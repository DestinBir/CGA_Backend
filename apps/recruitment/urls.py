from django.urls import path

from . import views

app_name = 'recruitment'
urlpatterns = [path('<uuid:token>/', views.offer, name='offer')]
