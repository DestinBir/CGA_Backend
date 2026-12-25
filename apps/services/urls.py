"""
Services app URL configuration
"""

from django.urls import path
from . import views

app_name = 'services'

urlpatterns = [
    # Service CRUD
    path('', views.ServiceListView.as_view(), name='list'),
    path('create/', views.ServiceCreateView.as_view(), name='create'),
    path('<int:pk>/', views.ServiceDetailView.as_view(), name='detail'),
    path('<int:pk>/edit/', views.ServiceUpdateView.as_view(), name='edit'),
    path('<int:pk>/delete/', views.ServiceDeleteView.as_view(), name='delete'),

    # Service Features
    path('<int:service_pk>/features/add/', views.ServiceFeatureCreateView.as_view(), name='feature_add'),
    path('features/<int:pk>/delete/', views.ServiceFeatureDeleteView.as_view(), name='feature_delete'),

    # Service Carousel
    path('<int:service_pk>/carousel/add/', views.ServiceCarouselCreateView.as_view(), name='carousel_add'),
    path('carousel/<int:pk>/delete/', views.ServiceCarouselDeleteView.as_view(), name='carousel_delete'),
]
