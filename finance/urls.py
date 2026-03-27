"""
Finance app URL configuration
"""

from django.urls import path
from . import views

app_name = 'finance'

urlpatterns = [
    # Finance Dashboard
    path('dashboard/', views.finance_dashboard, name='dashboard'),
    
    # Invoice URLs
    path('invoices/', views.InvoiceListView.as_view(), name='invoice_list'),
    path('invoices/<int:pk>/', views.InvoiceDetailView.as_view(), name='invoice_detail'),
    path('invoices/<int:invoice_id>/pdf/', views.download_invoice_pdf, name='invoice_pdf'),
    path('invoices/<int:invoice_id>/send/', views.send_invoice_email, name='send_invoice'),
    path('invoices/<int:invoice_id>/payment/', views.record_payment, name='record_payment'),
    
    # Proforma URLs
    path('proformas/', views.ProformaListView.as_view(), name='proforma_list'),
    path('proformas/<int:pk>/', views.ProformaDetailView.as_view(), name='proforma_detail'),
    path('proformas/<int:proforma_id>/pdf/', views.download_proforma_pdf, name='proforma_pdf'),
    path('proformas/<int:proforma_id>/convert/', views.convert_proforma_to_invoice, name='convert_proforma'),
]
