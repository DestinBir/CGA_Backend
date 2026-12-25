from django.urls import path
from . import views
from .security_views import SecurityMonitoringView
from .suggestion_views import field_suggestions

app_name = 'dashboard'

urlpatterns = [
    path('field-suggestions/', field_suggestions, name='field_suggestions'),
    path('security/', SecurityMonitoringView.as_view(), name='security_monitoring'),
    path('inbox/', views.ConversationListView.as_view(), name='inbox'),
    path('inbox/create/', views.ConversationCreateView.as_view(), name='conversation_create'),
    path('inbox/<int:pk>/', views.ConversationDetailView.as_view(), name='conversation_detail'),
    path('inbox/<int:pk>/delete/', views.ConversationDeleteView.as_view(), name='conversation_delete'),
    path('inbox/bulk-delete/', views.ConversationBulkDeleteView.as_view(), name='conversation_bulk_delete'),
    path('finance/transactions/', views.TransactionListView.as_view(), name='transaction_list'),
    path('finance/external/', views.ExternalTransactionListView.as_view(), name='external_list'),
    path('finance/external/create/', views.ExternalTransactionCreateView.as_view(), name='external_create'),
    path('finance/external/<int:pk>/', views.ExternalTransactionDetailView.as_view(), name='external_detail'),
    path('finance/external/<int:pk>/edit/', views.ExternalTransactionUpdateView.as_view(), name='external_update'),
    path('finance/external/<int:pk>/delete/', views.ExternalTransactionDeleteView.as_view(), name='external_delete'),
    path('finance/balance-sheet/', views.BalanceSheetView.as_view(), name='balance_sheet'),
    path('finance/balance-sheet/pdf/', views.BalanceSheetPDFView.as_view(), name='balance_sheet_pdf'),
    path('finance/awards/', views.AwardListView.as_view(), name='award_list'),
    path('finance/awards/create/', views.AwardCreateView.as_view(), name='award_create'),
    path('finance/awards/<int:pk>/', views.AwardDetailView.as_view(), name='award_detail'),
    path('finance/awards/<int:pk>/edit/', views.AwardUpdateView.as_view(), name='award_update'),
    path('finance/awards/<int:pk>/delete/', views.AwardDeleteView.as_view(), name='award_delete'),
    path('careers/applications/', views.JobApplicationListView.as_view(), name='job_applications'),
    path('careers/applications/<int:pk>/', views.JobApplicationDetailView.as_view(), name='job_application_detail'),
    path('careers/applications/<int:pk>/archive/', views.JobApplicationArchiveView.as_view(), name='job_application_delete'),
    path('careers/listings/', views.JobListingListView.as_view(), name='job_listings'),
    path('careers/listings/create/', views.JobListingCreateView.as_view(), name='job_listing_create'),
    path('careers/listings/<int:pk>/', views.JobListingDetailView.as_view(), name='job_listing_detail'),
    path('careers/listings/<int:pk>/edit/', views.JobListingUpdateView.as_view(), name='job_listing_update'),
    path('careers/listings/<int:pk>/delete/', views.JobListingDeleteView.as_view(), name='job_listing_delete'),
    path('careers/listings/<int:pk>/questions/', views.JobListingQuestionsView.as_view(), name='job_listing_questions'),
    path('traffic/', views.TrafficView.as_view(), name='traffic'),
    path('notifications/create/', views.NotificationCreateView.as_view(), name='notification_create'),
    # Dashboard principal
    path('', views.DashboardHomeView.as_view(), name='home'),
    path('layout/', views.DashboardLayoutView.as_view(), name='layout'),
    
    # Clients
    path('clients/', views.ClientListView.as_view(), name='client_list'),
    path('clients/create/', views.ClientCreateView.as_view(), name='client_create'),
    path('clients/<int:pk>/', views.ClientDetailView.as_view(), name='client_detail'),
    path('clients/<int:pk>/edit/', views.ClientUpdateView.as_view(), name='client_update'),
    path('clients/<int:pk>/delete/', views.ClientDeleteView.as_view(), name='client_delete'),
    path('clients/<int:pk>/partner/', views.ClientPartnerLinkView.as_view(), name='client_partner_link'),
    path('clients/<int:pk>/partner/create/', views.ClientPartnerCreateView.as_view(), name='client_partner_create'),
    
    # Projets
    path('projects/', views.ProjectListView.as_view(), name='project_list'),
    path('projects/create/', views.ProjectCreateView.as_view(), name='project_create'),
    path('projects/<int:pk>/', views.ProjectDetailView.as_view(), name='project_detail'),
    path('projects/<int:pk>/edit/', views.ProjectUpdateView.as_view(), name='project_update'),
    path('projects/<int:pk>/delete/', views.ProjectDeleteView.as_view(), name='project_delete'),
    path('projects/<int:pk>/portfolio/', views.ProjectPortfolioLinkView.as_view(), name='project_portfolio_link'),
    path('projects/<int:pk>/portfolio/create/', views.ProjectPortfolioCreateView.as_view(), name='project_portfolio_create'),
    
    # Finance
    path('finance/', views.FinanceOverviewView.as_view(), name='finance_overview'),
    path('finance/invoices/', views.InvoiceListView.as_view(), name='invoice_list'),
    path('finance/invoices/create/', views.InvoiceCreateView.as_view(), name='invoice_create'),
    path('finance/invoices/<int:pk>/', views.InvoiceDetailView.as_view(), name='invoice_detail'),
    path('finance/invoices/<int:pk>/edit/', views.InvoiceUpdateView.as_view(), name='invoice_update'),
    path('finance/invoices/<int:pk>/delete/', views.InvoiceDeleteView.as_view(), name='invoice_delete'),
    path('finance/invoices/<int:pk>/status/<str:new_status>/', views.InvoiceStatusUpdateView.as_view(), name='invoice_status_update'),
    path('finance/invoices/<int:pk>/pdf/', views.InvoicePDFView.as_view(), name='invoice_pdf'),
    path('finance/invoices/<int:pk>/send/', views.InvoiceSendView.as_view(), name='invoice_send'),
    
    # Proformas
    path('finance/proformas/', views.ProformaListView.as_view(), name='proforma_list'),
    path('finance/proformas/create/', views.ProformaCreateView.as_view(), name='proforma_create'),
    path('finance/proformas/<int:pk>/', views.ProformaDetailView.as_view(), name='proforma_detail'),
    path('finance/proformas/<int:pk>/edit/', views.ProformaUpdateView.as_view(), name='proforma_update'),
    path('finance/proformas/<int:pk>/delete/', views.ProformaDeleteView.as_view(), name='proforma_delete'),
    path('finance/proformas/<int:pk>/status/<str:new_status>/', views.ProformaStatusUpdateView.as_view(), name='proforma_status_update'),
    path('finance/proformas/<int:pk>/pdf/', views.ProformaPDFView.as_view(), name='proforma_pdf'),
    path('finance/proformas/<int:pk>/send/', views.ProformaSendView.as_view(), name='proforma_send'),
    path('finance/proformas/<int:pk>/convert/', views.ProformaConvertToInvoiceView.as_view(), name='proforma_convert'),
    
    path('finance/payments/', views.PaymentListView.as_view(), name='payment_list'),
    path('finance/payments/create/', views.PaymentCreateView.as_view(), name='payment_create'),
    path('finance/payments/<int:pk>/', views.PaymentDetailView.as_view(), name='payment_detail'),
    path('finance/payments/<int:pk>/edit/', views.PaymentUpdateView.as_view(), name='payment_update'),
    path('finance/payments/<int:pk>/delete/', views.PaymentDeleteView.as_view(), name='payment_delete'),
    path('finance/expenses/', views.ExpenseListView.as_view(), name='expense_list'),
    path('finance/expenses/create/', views.ExpenseCreateView.as_view(), name='expense_create'),
    path('finance/expenses/<int:pk>/edit/', views.ExpenseUpdateView.as_view(), name='expense_update'),
    path('finance/expenses/<int:pk>/delete/', views.ExpenseDeleteView.as_view(), name='expense_delete'),
    path('finance/reports/', views.FinancialReportListView.as_view(), name='report_list'),
    path('finance/reports/generate/', views.GenerateReportView.as_view(), name='generate_report'),
    path('reports/team/', views.TeamReportHistoryListView.as_view(), name='team_report_list'),
    path('reports/team/<int:pk>/', views.TeamReportHistoryDetailView.as_view(), name='team_report_detail'),
    path('reports/team/<int:pk>/review/', views.MarkTeamReportReviewedView.as_view(), name='team_report_mark_reviewed'),
    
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
    
    # Contacts & Quotes
    path('contacts/', views.ContactListView.as_view(), name='contact_list'),
    path('contacts/bulk-status/', views.ContactBulkStatusView.as_view(), name='contact_bulk_status'),
    path('contacts/bulk-delete/', views.ContactBulkDeleteView.as_view(), name='contact_bulk_delete'),
    path('contacts/<int:pk>/delete/', views.ContactDeleteView.as_view(), name='contact_delete'),
    path('contacts/<int:pk>/', views.ContactDetailView.as_view(), name='contact_detail'),
    
    # Newsletter - Abonnés
    path('newsletter/subscribers/', views.NewsletterSubscriberListView.as_view(), name='newsletter_subscribers'),
    path('newsletter/subscribers/export/', views.NewsletterSubscriberExportView.as_view(), name='newsletter_subscribers_export'),
    path('newsletter/subscribers/<int:pk>/delete/', views.NewsletterSubscriberDeleteView.as_view(), name='newsletter_subscriber_delete'),
    
    # Newsletter - Gestion des newsletters
    path('newsletter/', views.NewsletterListView.as_view(), name='newsletter_list'),
    path('newsletter/create/', views.NewsletterCreateView.as_view(), name='newsletter_create'),
    path('newsletter/<int:pk>/', views.NewsletterDetailView.as_view(), name='newsletter_detail'),
    path('newsletter/<int:pk>/edit/', views.NewsletterEditView.as_view(), name='newsletter_edit'),
    path('newsletter/<int:pk>/delete/', views.NewsletterDeleteView.as_view(), name='newsletter_delete'),
    path('newsletter/<int:pk>/send/', views.NewsletterSendView.as_view(), name='newsletter_send'),
    path('newsletter/<int:newsletter_id>/logs/', views.NewsletterLogListView.as_view(), name='newsletter_logs'),
    
    path('quotes/', views.QuoteListView.as_view(), name='quote_list'),
    path('quotes/<int:pk>/delete/', views.QuoteDeleteView.as_view(), name='quote_delete'),
    path('quotes/<int:pk>/', views.QuoteDetailView.as_view(), name='quote_detail'),
    
    # Notifications
    path('notifications/', views.NotificationListView.as_view(), name='notifications'),
    path('notifications/mark-all-read/', views.MarkAllNotificationsReadView.as_view(), name='mark_all_notifications_read'),
    path('notifications/bulk-mark-read/', views.NotificationBulkMarkReadView.as_view(), name='notification_bulk_mark_read'),
    path('notifications/bulk-delete/', views.NotificationBulkDeleteView.as_view(), name='notification_bulk_delete'),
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
    path('users/bulk-delete/', views.UserBulkDeleteView.as_view(), name='user_bulk_delete'),
    path('users/bulk-status/', views.UserBulkStatusView.as_view(), name='user_bulk_status'),
    
    # Site Settings
    path('settings/site/', views.SiteSettingsView.as_view(), name='site_settings'),

    # Site Content
    path('content/homepage/', views.HomePageContentView.as_view(), name='content_homepage'),
    path('content/testimonials/', views.TestimonialListView.as_view(), name='testimonial_list'),
    path('content/testimonials/create/', views.TestimonialCreateView.as_view(), name='testimonial_create'),
    path('content/testimonials/<int:pk>/edit/', views.TestimonialUpdateView.as_view(), name='testimonial_update'),
    path('content/testimonials/<int:pk>/delete/', views.TestimonialDeleteView.as_view(), name='testimonial_delete'),
    path('content/team/', views.TeamMemberListView.as_view(), name='team_list'),
    path('content/team/create/', views.TeamMemberCreateView.as_view(), name='team_create'),
    path('content/team/<int:pk>/edit/', views.TeamMemberUpdateView.as_view(), name='team_update'),
    path('content/team/<int:pk>/delete/', views.TeamMemberDeleteView.as_view(), name='team_delete'),
    path('content/technologies/', views.TechnologyListView.as_view(), name='technology_list'),
    path('content/technologies/create/', views.TechnologyCreateView.as_view(), name='technology_create'),
    path('content/technologies/<int:pk>/', views.TechnologyDetailView.as_view(), name='technology_detail'),
    path('content/technologies/<int:pk>/edit/', views.TechnologyUpdateView.as_view(), name='technology_update'),
    path('content/technologies/<int:pk>/delete/', views.TechnologyDeleteView.as_view(), name='technology_delete'),
    path('content/portfolio/', views.PortfolioProjectListView.as_view(), name='portfolio_list'),
    path('content/portfolio/create/', views.PortfolioProjectCreateView.as_view(), name='portfolio_create'),
    path('content/portfolio/<int:pk>/edit/', views.PortfolioProjectUpdateView.as_view(), name='portfolio_update'),
    path('content/portfolio/<int:pk>/delete/', views.PortfolioProjectDeleteView.as_view(), name='portfolio_delete'),
    path('content/legal-pages/', views.LegalPageListView.as_view(), name='legal_page_list'),
    path('content/legal-pages/create/', views.LegalPageCreateView.as_view(), name='legal_page_create'),
    path('content/legal-pages/<int:pk>/', views.LegalPageDetailView.as_view(), name='legal_page_detail'),
    path('content/legal-pages/<int:pk>/edit/', views.LegalPageUpdateView.as_view(), name='legal_page_update'),
    path('content/legal-pages/<int:pk>/delete/', views.LegalPageDeleteView.as_view(), name='legal_page_delete'),
    
    # Feedbacks (Avis & évaluations)
    path('feedbacks/', views.FeedbackListView.as_view(), name='feedback_list'),
    path('feedbacks/<int:pk>/', views.FeedbackDetailView.as_view(), name='feedback_detail'),
    path('feedbacks/<int:pk>/delete/', views.FeedbackDeleteView.as_view(), name='feedback_delete'),
    path('feedbacks/<int:pk>/approve/', views.FeedbackApproveView.as_view(), name='feedback_approve'),
    path('feedbacks/<int:pk>/reject/', views.FeedbackRejectView.as_view(), name='feedback_reject'),
    path('feedbacks/<int:pk>/feature/', views.FeedbackFeatureView.as_view(), name='feedback_feature'),
]
