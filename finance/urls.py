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
    path('invoices/create/', views.InvoiceCreateView.as_view(), name='invoice_create'),
    path('invoices/<int:pk>/', views.InvoiceDetailView.as_view(), name='invoice_detail'),
    path('invoices/<int:pk>/edit/', views.InvoiceUpdateView.as_view(), name='invoice_edit'),
    path('invoices/<int:pk>/delete/', views.InvoiceDeleteView.as_view(), name='invoice_delete'),
    path('invoices/<int:invoice_id>/pdf/', views.download_invoice_pdf, name='invoice_pdf'),
    path('invoices/<int:invoice_id>/send/', views.send_invoice_email, name='send_invoice'),
    path('invoices/<int:invoice_id>/payment/', views.record_payment, name='record_payment'),
    
    # Proforma URLs
    path('proformas/', views.ProformaListView.as_view(), name='proforma_list'),
    path('proformas/create/', views.ProformaCreateView.as_view(), name='proforma_create'),
    path('proformas/<int:pk>/', views.ProformaDetailView.as_view(), name='proforma_detail'),
    path('proformas/<int:pk>/edit/', views.ProformaUpdateView.as_view(), name='proforma_edit'),
    path('proformas/<int:pk>/delete/', views.ProformaDeleteView.as_view(), name='proforma_delete'),
    path('proformas/<int:proforma_id>/pdf/', views.download_proforma_pdf, name='proforma_pdf'),
    path('proformas/<int:proforma_id>/send/', views.send_proforma_email, name='send_proforma'),
    path('proformas/<int:proforma_id>/convert/', views.convert_proforma_to_invoice, name='convert_proforma'),
    
    # Expense URLs
    path('expenses/', views.ExpenseListView.as_view(), name='expense_list'),
    path('expenses/create/', views.ExpenseCreateView.as_view(), name='expense_create'),
    path('expenses/<int:pk>/edit/', views.ExpenseUpdateView.as_view(), name='expense_edit'),
    path('expenses/<int:pk>/delete/', views.ExpenseDeleteView.as_view(), name='expense_delete'),
]
