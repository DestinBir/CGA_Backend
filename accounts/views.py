from django.shortcuts import render, redirect
from django.contrib.auth.views import LoginView as DjangoLoginView, PasswordChangeView as DjangoPasswordChangeView
from django.contrib.auth.mixins import LoginRequiredMixin
from django.contrib.auth import login
from django.core.cache import cache
from django.views.generic import TemplateView, UpdateView, FormView
from django.urls import reverse_lazy, reverse
from django.contrib import messages
from .forms import LoginForm, ProfileEditForm, ForgotPasswordForm, ResetPasswordForm
from .models import User, PasswordResetCode


# Brute-force protection for the login form.
LOGIN_MAX_ATTEMPTS = 5
LOGIN_LOCKOUT_SECONDS = 900  # 15 minutes


def _client_ip(request):
    forwarded = request.META.get('HTTP_X_FORWARDED_FOR', '')
    if forwarded:
        return forwarded.split(',')[0].strip()
    return request.META.get('REMOTE_ADDR', 'unknown')


def _login_keys(request, username=''):
    keys = [f'login:ip:{_client_ip(request)}']
    username = (username or '').strip().lower()
    if username:
        keys.append(f'login:user:{username}')
    return keys


def _is_login_locked(request, username=''):
    for key in _login_keys(request, username):
        try:
            if cache.get(key, 0) >= LOGIN_MAX_ATTEMPTS:
                return True
        except Exception:
            pass
    return False


def _record_login_failure(request, username=''):
    for key in _login_keys(request, username):
        try:
            if not cache.add(key, 1, LOGIN_LOCKOUT_SECONDS):
                cache.incr(key)
        except Exception:
            pass


def _clear_login_failures(request, username=''):
    for key in _login_keys(request, username):
        try:
            cache.delete(key)
        except Exception:
            pass


class LoginView(DjangoLoginView):
    template_name = 'accounts/login.html'
    form_class = LoginForm
    redirect_authenticated_user = True

    def post(self, request, *args, **kwargs):
        username = request.POST.get('username', '')
        if _is_login_locked(request, username):
            form = self.get_form()
            form.add_error(
                None,
                "Trop de tentatives de connexion. Veuillez réessayer dans quelques minutes.",
            )
            return self.render_to_response(self.get_context_data(form=form))
        return super().post(request, *args, **kwargs)

    def form_invalid(self, form):
        _record_login_failure(self.request, self.request.POST.get('username', ''))
        return super().form_invalid(form)

    def form_valid(self, form):
        _clear_login_failures(self.request, form.cleaned_data.get('username', ''))
        return super().form_valid(form)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['page_title'] = 'Connexion'
        return context

class PasswordChangeView(LoginRequiredMixin, DjangoPasswordChangeView):
    template_name = 'accounts/password_change.html'
    success_url = reverse_lazy('accounts:profile')

    def form_valid(self, form):
        response = super().form_valid(form)
        self.request.user.must_change_password = False
        self.request.user.save(update_fields=['must_change_password'])
        messages.success(self.request, 'Mot de passe modifié avec succès.')
        return response

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['page_title'] = 'Changer le mot de passe'
        return context

class ProfileView(LoginRequiredMixin, TemplateView):
    template_name = 'accounts/profile.html'
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['page_title'] = 'Mon Profil'
        return context

class ProfileEditView(LoginRequiredMixin, UpdateView):
    model = User
    form_class = ProfileEditForm
    template_name = 'accounts/profile_edit.html'
    success_url = reverse_lazy('accounts:profile')
    
    def get_object(self):
        return self.request.user
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['page_title'] = 'Modifier le Profil'
        return context


class ForgotPasswordView(FormView):
    template_name = 'accounts/forgot_password.html'
    form_class = ForgotPasswordForm
    success_url = reverse_lazy('accounts:login')
    generic_message = (
        'Si un compte existe avec cette adresse, un code de vérification '
        'a été envoyé.'
    )
    max_attempts = 5
    window_seconds = 3600

    def _client_ip(self):
        forwarded = self.request.META.get('HTTP_X_FORWARDED_FOR', '')
        if forwarded:
            return forwarded.split(',')[0].strip()
        return self.request.META.get('REMOTE_ADDR', 'unknown')

    def _is_rate_limited(self, email):
        from django.core.cache import cache
        keys = [f'pwreset:ip:{self._client_ip()}', f'pwreset:email:{email.lower()}']
        for key in keys:
            try:
                if cache.get(key, 0) >= self.max_attempts:
                    return True
            except Exception:
                pass
        for key in keys:
            try:
                cache.set(key, cache.get(key, 0) + 1, self.window_seconds)
            except Exception:
                pass
        return False

    def form_valid(self, form):
        email = form.cleaned_data['email'].strip()

        # Throttle reset requests to prevent spam / brute-forcing codes.
        if self._is_rate_limited(email):
            messages.success(self.request, self.generic_message)
            return super().form_valid(form)

        try:
            user = User.objects.get(email__iexact=email)
        except User.DoesNotExist:
            user = None

        if user is not None:
            reset_code = PasswordResetCode.objects.create(user=user)
            subject = 'CGA - Code de réinitialisation de mot de passe'
            message = f"""Bonjour {user.get_full_name() or user.username},

Vous avez demandé la réinitialisation de votre mot de passe.

Voici votre code de vérification unique : {reset_code.code}

Ce code expire dans 15 minutes.

Si vous n'avez pas demandé cette réinitialisation, ignorez cet email.

Cordialement,
L'équipe CGA"""
            try:
                from core.notifications.email import send_email_async
                send_email_async(subject, [user.email], html_message=message.replace('\n', '<br>'), from_email='noreply@codegrowthalive.com')
            except Exception:
                pass

        # Always return the same message to avoid account enumeration.
        messages.success(self.request, self.generic_message)
        return super().form_valid(form)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['page_title'] = 'Mot de passe oublié'
        return context


class ResetPasswordView(FormView):
    template_name = 'accounts/reset_password.html'
    form_class = ResetPasswordForm

    def dispatch(self, request, *args, **kwargs):
        reset_code = PasswordResetCode.objects.filter(code=self.kwargs['code'], is_used=False).first()
        if reset_code is None or not reset_code.is_valid:
            messages.error(request, 'Ce code de réinitialisation est invalide ou a expiré. Veuillez en demander un nouveau.')
            return redirect('accounts:forgot_password')
        self.reset_code = reset_code
        return super().dispatch(request, *args, **kwargs)

    def form_valid(self, form):
        # Re-check validity to close the race window between dispatch and submit.
        if not self.reset_code.is_valid:
            messages.error(self.request, 'Ce code de réinitialisation est invalide ou a expiré. Veuillez en demander un nouveau.')
            return redirect('accounts:forgot_password')
        user = self.reset_code.user
        password = form.cleaned_data['new_password1']
        user.set_password(password)
        user.must_change_password = False
        user.save(update_fields=['password', 'must_change_password'])
        self.reset_code.is_used = True
        self.reset_code.save(update_fields=['is_used'])
        login(self.request, user)
        messages.success(self.request, 'Mot de passe réinitialisé avec succès.')
        return redirect('dashboard:home')

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['page_title'] = 'Réinitialiser le mot de passe'
        context['code_valid'] = self.reset_code.is_valid
        context['reset_code'] = self.reset_code
        return context

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs['user'] = self.reset_code.user
        return kwargs
