from django.urls import path
from django.contrib.auth import views as auth_views
from django.views.generic.base import RedirectView
from . import views

app_name = 'accounts'

urlpatterns = [
    path('login/', views.LoginView.as_view(), name='login'),
    path('login/verify/', views.TwoFactorView.as_view(), name='two_factor'),
    path('logout/', auth_views.LogoutView.as_view(), name='logout'),
    path('profile/', RedirectView.as_view(url='/dashboard/profile/', permanent=False), name='profile'),
    path('profile/edit/', RedirectView.as_view(url='/dashboard/profile/', permanent=False), name='profile_edit'),
    path('password/change/', views.PasswordChangeView.as_view(), name='password_change'),
    path('password/forgot/', views.ForgotPasswordView.as_view(), name='forgot_password'),
    path('password/reset/<str:code>/', views.ResetPasswordView.as_view(), name='reset_password'),
]
