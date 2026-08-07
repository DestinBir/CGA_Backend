from django.urls import path

from . import views

app_name = 'website'

urlpatterns = [
    path('', views.home, name='home'),
    path('services/', views.services, name='services'),
    path('portfolio/', views.portfolio, name='portfolio'),
    path('demande-devis/', views.quote_request, name='quote_request'),
    path('contact/', views.contact, name='contact'),
]
