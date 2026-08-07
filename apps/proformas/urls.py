from django.urls import path

from . import views

app_name = 'proformas'

urlpatterns = [
    path('', views.ProformaListView.as_view(), name='list'),
    path('new/', views.ProformaCreateView.as_view(), name='create'),
    path('<int:pk>/', views.ProformaDetailView.as_view(), name='detail'),
    path('<int:pk>/edit/', views.ProformaUpdateView.as_view(), name='update'),
    path('<int:pk>/delete/', views.ProformaDeleteView.as_view(), name='delete'),
    path('<int:pk>/action/<str:action>/', views.proforma_action, name='action'),
    path('<int:pk>/create-order/', views.proforma_create_order, name='create_order'),
    path('<int:pk>/convert-invoice/', views.proforma_convert_invoice, name='convert_invoice'),
    path('<int:pk>/pdf/', views.proforma_pdf, name='pdf'),
]
