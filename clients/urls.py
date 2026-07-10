"""
Clients app URL configuration
"""

from django.urls import path
from . import views

app_name = 'clients'

urlpatterns = [
    # Client CRUD
    path('', views.ClientListView.as_view(), name='list'),
    path('create/', views.ClientCreateView.as_view(), name='create'),
    path('<int:pk>/', views.ClientDetailView.as_view(), name='detail'),
    path('<int:pk>/edit/', views.ClientUpdateView.as_view(), name='edit'),
    path('<int:pk>/delete/', views.ClientDeleteView.as_view(), name='delete'),

    # Client Documents
    path('<int:client_pk>/documents/upload/', views.ClientDocumentCreateView.as_view(), name='document_upload'),
    path('documents/<int:pk>/delete/', views.ClientDocumentDeleteView.as_view(), name='document_delete'),
]
