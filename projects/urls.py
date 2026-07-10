"""
Projects app URL configuration
"""

from django.urls import path
from . import views

app_name = 'projects'

urlpatterns = [
    # Project CRUD
    path('', views.ProjectListView.as_view(), name='list'),
    path('create/', views.ProjectCreateView.as_view(), name='create'),
    path('<int:pk>/', views.ProjectDetailView.as_view(), name='detail'),
    path('<int:pk>/edit/', views.ProjectUpdateView.as_view(), name='edit'),
    path('<int:pk>/delete/', views.ProjectDeleteView.as_view(), name='delete'),

    # Milestone CRUD (nested under project)
    path('<int:project_pk>/milestones/create/', views.MilestoneCreateView.as_view(), name='milestone_create'),
    path('milestones/<int:pk>/edit/', views.MilestoneUpdateView.as_view(), name='milestone_edit'),
    path('milestones/<int:pk>/delete/', views.MilestoneDeleteView.as_view(), name='milestone_delete'),

    # Document CRUD (nested under project)
    path('<int:project_pk>/documents/upload/', views.ProjectDocumentCreateView.as_view(), name='document_upload'),
    path('documents/<int:pk>/delete/', views.ProjectDocumentDeleteView.as_view(), name='document_delete'),
]
