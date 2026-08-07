from django.urls import path

from . import views

app_name = 'quotations'

urlpatterns = [
    path('', views.QuotationListView.as_view(), name='list'),
    path('new/', views.QuotationCreateView.as_view(), name='create'),
    path('<int:pk>/', views.QuotationDetailView.as_view(), name='detail'),
    path('<int:pk>/edit/', views.QuotationUpdateView.as_view(), name='update'),
    path('<int:pk>/delete/', views.QuotationDeleteView.as_view(), name='delete'),
    path('<int:pk>/add-file/', views.quotation_add_file, name='add_file'),
    path('<int:pk>/action/<str:action>/', views.quotation_action, name='action'),
    path('<int:pk>/duplicate/', views.quotation_duplicate, name='duplicate'),
    path('<int:pk>/convert/', views.quotation_convert, name='convert'),
    path('<int:pk>/pdf/', views.quotation_pdf, name='pdf'),
]
