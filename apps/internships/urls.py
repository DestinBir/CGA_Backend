from django.urls import path

from . import views

app_name = 'internships'

urlpatterns = [
    path('careers/internships/', views.InternshipListView.as_view(), name='list'),
    path('careers/internships/<slug:slug>/', views.InternshipDetailView.as_view(), name='detail'),
    path('careers/internships/<slug:slug>/apply/', views.InternshipApplyView.as_view(), name='apply'),
    path('interns/', views.InternDirectoryView.as_view(), name='intern_directory'),
    path('interns/<slug:slug>/', views.InternProfileView.as_view(), name='intern_profile'),
    path('certificate/verify/', views.CertificateVerifyView.as_view(), name='certificate_verify'),
    path('certificate/verify/<uuid:uuid>/', views.CertificateVerifyResultView.as_view(), name='certificate_verify_result'),
    path('certificates/<int:pk>/download/', views.CertificateDownloadView.as_view(), name='certificate_download'),
    path('certificates/<int:pk>/preview/', views.CertificatePreviewView.as_view(), name='certificate_preview'),
    path('my/internships/', views.ApplicantDashboardView.as_view(), name='applicant_dashboard'),
    path('my/internships/chat/', views.InternMentorChatView.as_view(), name='intern_mentor_chat'),
    path('dashboard/internships/certificates/<uuid:uuid>/', views.DashboardCertificateDetailView.as_view(), name='dashboard_certificate_detail'),

    path('dashboard/internships/', views.DashboardInternshipListView.as_view(), name='dashboard_list'),
    path('dashboard/internships/create/', views.DashboardInternshipCreateView.as_view(), name='dashboard_create'),
    path('dashboard/internships/<int:pk>/', views.DashboardInternshipDetailView.as_view(), name='dashboard_detail'),
    path('dashboard/internships/<int:pk>/edit/', views.DashboardInternshipUpdateView.as_view(), name='dashboard_update'),
    path('dashboard/internships/<int:pk>/delete/', views.DashboardInternshipDeleteView.as_view(), name='dashboard_delete'),
    path('dashboard/internships/bulk-delete/', views.DashboardInternshipBulkDeleteView.as_view(), name='dashboard_bulk_delete'),
    path('dashboard/internships/applications/', views.DashboardApplicationListView.as_view(), name='dashboard_applications'),
    path('dashboard/internships/applications/<int:pk>/', views.DashboardApplicationDetailView.as_view(), name='dashboard_application_detail'),
    path('dashboard/internships/mentor/', views.MentorProgressDashboardView.as_view(), name='mentor_dashboard'),
    path('dashboard/internships/mentor/tasks/<int:pk>/toggle/', views.MentorTaskToggleView.as_view(), name='mentor_task_toggle'),
    path('dashboard/internships/interns/', views.DashboardInternListView.as_view(), name='dashboard_intern_list'),
    path('dashboard/internships/interns/create/', views.DashboardInternCreateView.as_view(), name='dashboard_intern_create'),
    path('dashboard/internships/interns/<int:pk>/', views.DashboardInternDetailView.as_view(), name='dashboard_intern_detail'),
    path('dashboard/internships/interns/<int:pk>/edit/', views.DashboardInternUpdateView.as_view(), name='dashboard_intern_update'),
    path('dashboard/internships/interns/<int:pk>/delete/', views.DashboardInternDeleteView.as_view(), name='dashboard_intern_delete'),
    path('dashboard/internships/interns/<int:pk>/send-certificate/', views.DashboardInternSendCertificateView.as_view(), name='dashboard_intern_send_certificate'),
]
