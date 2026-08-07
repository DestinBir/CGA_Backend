import secrets

from django.conf import settings
from django.contrib import messages
from django.contrib.auth import authenticate, login, logout, update_session_auth_hash
from django.contrib.auth.decorators import login_required
from django.core.mail import send_mail
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_POST

from apps.core.models import AuditLog

from .forms import (
    ChangePasswordForm,
    LoginForm,
    PasswordResetForm,
    PasswordResetRequestForm,
    ProfileForm,
)
from .models import User


def login_view(request):
    if request.user.is_authenticated:
        return redirect('dashboard:index')
    form = LoginForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        username = form.cleaned_data['username']
        password = form.cleaned_data['password']
        user = authenticate(request, username=username, password=password)
        if user is not None:
            if not user.is_active:
                messages.error(request, 'Ce compte est désactivé.')
                return redirect('authentication:login')
            login(request, user)
            AuditLog.objects.create(
                user=user, action='login', model_name='User',
                message=f'Connexion de {user.username}',
                ip=request.META.get('REMOTE_ADDR', ''),
            )
            if user.must_change_password:
                return redirect('authentication:change_password')
            return redirect('dashboard:index')
        messages.error(request, 'Nom d’utilisateur ou mot de passe incorrect.')
    return render(request, 'authentication/login.html', {'form': form})


@login_required
def logout_view(request):
    AuditLog.objects.create(
        user=request.user, action='logout', model_name='User',
        message=f'Déconnexion de {request.user.username}',
    )
    logout(request)
    return redirect('website:home')


def password_reset_request(request):
    form = PasswordResetRequestForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        value = form.cleaned_data['username_or_email']
        user = User.objects.filter(username=value).first() or User.objects.filter(email=value).first()
        if user:
            code = secrets.token_urlsafe(6)
            user.set_password(code)
            user.must_change_password = True
            user.save(update_fields=['password', 'must_change_password'])
            send_mail(
                'Réinitialisation de mot de passe — JPS Printing',
                f'Votre mot de passe temporaire est : {code}\nConnectez-vous et changez-le immédiatement.',
                settings.DEFAULT_FROM_EMAIL,
                [user.email or user.username],
            )
            messages.success(request, 'Un mot de passe temporaire a été envoyé.')
        else:
            messages.warning(request, 'Aucun compte trouvé avec ces informations.')
        return redirect('authentication:login')
    return render(request, 'authentication/password_reset_request.html', {'form': form})


def password_reset_confirm(request, user_id):
    user = User.objects.filter(pk=user_id).first()
    form = PasswordResetForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        if user:
            user.set_password(form.cleaned_data['new_password'])
            user.must_change_password = False
            user.save()
            messages.success(request, 'Mot de passe réinitialisé.')
        return redirect('authentication:login')
    return render(request, 'authentication/password_reset_confirm.html', {'form': form})


@login_required
def profile_view(request):
    form = ProfileForm(request.POST or None, request.FILES or None, instance=request.user)
    if request.method == 'POST' and form.is_valid():
        form.save()
        messages.success(request, 'Profil mis à jour.')
        return redirect('authentication:profile')
    return render(request, 'authentication/profile.html', {'form': form})


@login_required
def change_password_view(request):
    form = ChangePasswordForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        if not request.user.check_password(form.cleaned_data['current_password']):
            messages.error(request, 'Mot de passe actuel incorrect.')
        else:
            request.user.set_password(form.cleaned_data['new_password'])
            request.user.must_change_password = False
            request.user.save()
            update_session_auth_hash(request, request.user)
            messages.success(request, 'Mot de passe changé.')
            return redirect('dashboard:index')
    return render(request, 'authentication/change_password.html', {'form': form})


@login_required
def users_list(request):
    users = User.objects.filter(is_active=True).order_by('username')
    return render(request, 'authentication/users.html', {'users': users})


@login_required
def users_detail(request, pk):
    user = User.objects.get(pk=pk)
    return render(request, 'authentication/user_detail.html', {'user': user})
