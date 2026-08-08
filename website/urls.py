from django.urls import path
from . import views

app_name = 'website'

urlpatterns = [
    path('', views.HomeView.as_view(), name='home'),
    path('about/', views.AboutView.as_view(), name='about'),
    path('services/', views.ServicesView.as_view(), name='services'),
    path('services/codega/', views.ServicePoleDetailView.as_view(), {'pole': 'codega'}, name='service_codega'),
    path('services/cga-design/', views.ServicePoleDetailView.as_view(), {'pole': 'cga-design'}, name='service_cga_design'),
    path('services/formation/', views.ServicePoleDetailView.as_view(), {'pole': 'formation'}, name='service_formation'),
    path('services/cga-network/', views.ServicePoleDetailView.as_view(), {'pole': 'cga-network'}, name='service_cga_network'),
    path('service/<slug:slug>/', views.ServiceDetailView.as_view(), name='service_detail'),
    path('portfolio/', views.PortfolioView.as_view(), name='portfolio'),
    path('portfolio/<slug:slug>/', views.PortfolioProjectDetailView.as_view(), name='portfolio_detail'),
    path('team/<slug:slug>/', views.TeamMemberDetailView.as_view(), name='team_member'),
    path('contact/', views.ContactView.as_view(), name='contact'),
    path('quote/', views.QuoteView.as_view(), name='quote'),
    path('careers/apply/', views.JobApplicationView.as_view(), name='job_application'),
    path('careers/internship/', views.JobApplicationView.as_view(), {'type': 'internship'}, name='internship_application'),
    path('careers/jobs/', views.JobListingsView.as_view(), name='job_listings'),
    path('careers/jobs/<slug:slug>/', views.JobListingDetailView.as_view(), name='job_detail'),
    path('careers/internships/', views.InternshipListingsView.as_view(), name='internship_listings'),
    path('newsletter/', views.NewsletterSubscribeView.as_view(), name='newsletter'),
    path('newsletter/subscribe/', views.NewsletterSubscribeView.as_view(), name='newsletter_subscribe'),
    path('newsletter/confirm/<uuid:token>/', views.NewsletterConfirmSubscribeView.as_view(), name='newsletter_confirm'),
    path('newsletter/unsubscribe/<uuid:token>/', views.NewsletterUnsubscribeView.as_view(), name='newsletter_unsubscribe'),
    path('legal/<slug:slug>/', views.LegalPageView.as_view(), name='legal_page'),
    
    # Feedbacks (Avis & évaluations)
    path('feedbacks/', views.FeedbackListView.as_view(), name='feedback_list'),
    path('feedbacks/add/', views.FeedbackCreateView.as_view(), name='feedback_create'),
    path('feedbacks/<int:pk>/', views.FeedbackDetailView.as_view(), name='feedback_detail'),
]
