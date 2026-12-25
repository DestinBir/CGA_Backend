from django.urls import path

from . import views

app_name = 'startups'

KIND = '<str:kind>'

urlpatterns = [
    path('', views.StartupListView.as_view(), name='list'),
    path('create/', views.StartupCreateView.as_view(), name='create'),
    path('<int:pk>/', views.StartupDetailView.as_view(), name='detail'),
    path('<int:pk>/edit/', views.StartupUpdateView.as_view(), name='update'),
    path('<int:pk>/delete/', views.StartupDeleteView.as_view(), name='delete'),

    path('programs/', views.CohortListView.as_view(), name='cohort_list'),
    path('programs/create/', views.CohortCreateView.as_view(), name='cohort_create'),
    path('programs/<int:pk>/edit/', views.CohortUpdateView.as_view(), name='cohort_update'),
    path('programs/<int:pk>/delete/', views.CohortDeleteView.as_view(), name='cohort_delete'),

    # founders, KPIs, funding rounds, milestones, mentoring sessions
    path(f'<int:startup_pk>/{KIND}/add/', views.ChildCreateView.as_view(), name='child_create'),
    path(f'<int:startup_pk>/{KIND}/<int:pk>/edit/', views.ChildUpdateView.as_view(), name='child_update'),
    path(f'<int:startup_pk>/{KIND}/<int:pk>/delete/', views.ChildDeleteView.as_view(), name='child_delete'),
]
