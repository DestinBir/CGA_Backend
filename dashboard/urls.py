from django.urls import path
from . import views

app_name = 'dashboard'

urlpatterns = [
    # Dashboard principal
    path('', views.DashboardHomeView.as_view(), name='home'),
    
    # Clients
    path('clients/', views.ClientListView.as_view(), name='client_list'),
    path('clients/create/', views.ClientCreateView.as_view(), name='client_create'),
    path('clients/<int:pk>/', views.ClientDetailView.as_view(), name='client_detail'),
    path('clients/<int:pk>/edit/', views.ClientUpdateView.as_view(), name='client_update'),
    path('clients/<int:pk>/delete/', views.ClientDeleteView.as_view(), name='client_delete'),
    
    # Projets
    path('projects/', views.ProjectListView.as_view(), name='project_list'),
    path('projects/create/', views.ProjectCreateView.as_view(), name='project_create'),
    path('projects/<int:pk>/', views.ProjectDetailView.as_view(), name='project_detail'),
    path('projects/<int:pk>/edit/', views.ProjectUpdateView.as_view(), name='project_update'),
    path('projects/<int:pk>/delete/', views.ProjectDeleteView.as_view(), name='project_delete'),
    
    # Finance
    path('finance/', views.FinanceOverviewView.as_view(), name='finance_overview'),
    path('finance/invoices/', views.InvoiceListView.as_view(), name='invoice_list'),
    path('finance/invoices/create/', views.InvoiceCreateView.as_view(), name='invoice_create'),
    path('finance/invoices/<int:pk>/', views.InvoiceDetailView.as_view(), name='invoice_detail'),
    path('finance/invoices/<int:pk>/pdf/', views.InvoicePDFView.as_view(), name='invoice_pdf'),
    path('finance/payments/', views.PaymentListView.as_view(), name='payment_list'),
    path('finance/payments/create/', views.PaymentCreateView.as_view(), name='payment_create'),
    path('finance/expenses/', views.ExpenseListView.as_view(), name='expense_list'),
    path('finance/expenses/create/', views.ExpenseCreateView.as_view(), name='expense_create'),
    path('finance/reports/', views.FinancialReportListView.as_view(), name='report_list'),
    path('finance/reports/generate/', views.GenerateReportView.as_view(), name='generate_report'),
    
    # Services
    path('services/', views.ServiceListView.as_view(), name='service_list'),
    path('services/create/', views.ServiceCreateView.as_view(), name='service_create'),
    path('services/<int:pk>/', views.ServiceDetailView.as_view(), name='service_detail'),
    path('services/<int:pk>/edit/', views.ServiceUpdateView.as_view(), name='service_update'),
    path('services/<int:pk>/delete/', views.ServiceDeleteView.as_view(), name='service_delete'),
    # Carousel des services
    path('services/<int:service_pk>/carousel/add/', views.ServiceCarouselCreateView.as_view(), name='service_carousel_add'),
    path('services/<int:service_pk>/carousel/<int:pk>/edit/', views.ServiceCarouselUpdateView.as_view(), name='service_carousel_update'),
    path('services/<int:service_pk>/carousel/<int:pk>/delete/', views.ServiceCarouselDeleteView.as_view(), name='service_carousel_delete'),
    
    # AI & Analytics
    path('ai/', views.AIAnalyticsView.as_view(), name='ai_analytics'),
    path('ai/risk-alerts/', views.RiskAlertListView.as_view(), name='risk_alerts'),
    
    # Contacts & Quotes
    path('contacts/', views.ContactListView.as_view(), name='contact_list'),
    path('contacts/<int:pk>/', views.ContactDetailView.as_view(), name='contact_detail'),
    path('newsletter/', views.NewsletterSubscriberListView.as_view(), name='newsletter_list'),
    path('quotes/', views.QuoteListView.as_view(), name='quote_list'),
    path('quotes/<int:pk>/', views.QuoteDetailView.as_view(), name='quote_detail'),
    
    # Notifications
    path('notifications/', views.NotificationListView.as_view(), name='notifications'),
    path('notifications/<int:pk>/mark-read/', views.MarkNotificationReadView.as_view(), name='mark_notification_read'),
    
    # Partners
    path('partners/', views.PartnerListView.as_view(), name='partner_list'),
    path('partners/create/', views.PartnerCreateView.as_view(), name='partner_create'),
    path('partners/<int:pk>/edit/', views.PartnerUpdateView.as_view(), name='partner_update'),
    path('partners/<int:pk>/delete/', views.PartnerDeleteView.as_view(), name='partner_delete'),
    
    # Profile
    path('profile/', views.ProfileView.as_view(), name='profile'),
    
    # User Management
    path('users/', views.UserListView.as_view(), name='user_list'),
    path('users/create/', views.UserCreateView.as_view(), name='user_create'),
    path('users/<int:pk>/', views.UserDetailView.as_view(), name='user_detail'),
    path('users/<int:pk>/edit/', views.UserUpdateView.as_view(), name='user_update'),
    path('users/<int:pk>/delete/', views.UserDeleteView.as_view(), name='user_delete'),
    
    # Site Settings
    path('settings/site/', views.SiteSettingsView.as_view(), name='site_settings'),
    
    # Feedbacks (Avis & évaluations)
    path('feedbacks/', views.FeedbackListView.as_view(), name='feedback_list'),
    path('feedbacks/<int:pk>/', views.FeedbackDetailView.as_view(), name='feedback_detail'),
    path('feedbacks/<int:pk>/approve/', views.FeedbackApproveView.as_view(), name='feedback_approve'),
    path('feedbacks/<int:pk>/reject/', views.FeedbackRejectView.as_view(), name='feedback_reject'),
    path('feedbacks/<int:pk>/feature/', views.FeedbackFeatureView.as_view(), name='feedback_feature'),
]
