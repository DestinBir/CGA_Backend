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
    path('certificates/<uuid:uuid>/download/', views.CertificateDownloadView.as_view(), name='certificate_download'),
    path('certificates/<uuid:uuid>/preview/', views.CertificatePreviewView.as_view(), name='certificate_preview'),
    path('my/internships/', views.ApplicantDashboardView.as_view(), name='applicant_dashboard'),
    path('my/internships/chat/', views.InternMentorChatView.as_view(), name='intern_mentor_chat'),

    path('dashboard/applications/', views.DashboardApplicationListView.as_view(), name='dashboard_applications'),
    path('dashboard/applications/<int:pk>/', views.DashboardApplicationDetailView.as_view(), name='dashboard_application_detail'),
    path('dashboard/internships/mentor/', views.MentorProgressDashboardView.as_view(), name='mentor_dashboard'),
    path('dashboard/internships/mentor/tasks/<int:pk>/toggle/', views.MentorTaskToggleView.as_view(), name='mentor_task_toggle'),
    path('dashboard/internships/interns/', views.DashboardInternListView.as_view(), name='dashboard_intern_list'),
    path('dashboard/internships/interns/create/', views.DashboardInternCreateView.as_view(), name='dashboard_intern_create'),
    path('dashboard/internships/interns/<int:pk>/', views.DashboardInternDetailView.as_view(), name='dashboard_intern_detail'),
    path('dashboard/internships/interns/<int:pk>/edit/', views.DashboardInternUpdateView.as_view(), name='dashboard_intern_update'),
    path('dashboard/internships/interns/<int:pk>/delete/', views.DashboardInternDeleteView.as_view(), name='dashboard_intern_delete'),
    path('dashboard/internships/interns/<int:pk>/send-certificate/', views.DashboardInternSendCertificateView.as_view(), name='dashboard_intern_send_certificate'),
]
