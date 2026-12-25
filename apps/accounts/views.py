from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.mixins import LoginRequiredMixin
from django.contrib.auth.views import LoginView as DjangoLoginView, PasswordChangeView as DjangoPasswordChangeView
from django.db import transaction
from django.shortcuts import redirect
from django.urls import reverse_lazy
from django.utils import timezone
from django.utils.decorators import method_decorator
from django.views.decorators.cache import never_cache
from django.views.generic import FormView, TemplateView, UpdateView

from apps.access import totp
from apps.access.services import end_sessions
from apps.core.utils.ratelimit import rate_limit
from apps.dashboard.security import record_login_failure

from . import services
from .forms import ForgotPasswordForm, LoginForm, ProfileEditForm, ResetPasswordForm, TwoFactorForm
from .models import PasswordResetCode, User


class LoginView(DjangoLoginView):
    template_name = 'accounts/login.html'
    form_class = LoginForm
    redirect_authenticated_user = True

    def form_valid(self, form):
        user = form.get_user()
        remember = bool(self.request.POST.get('remember_me'))
        if totp.is_enabled(user):
            services.start_two_factor(self.request, user, remember, self.get_success_url())
            return redirect('accounts:two_factor')
        response = super().form_valid(form)
        if not remember:
            self.request.session.set_expiry(0)   # ends with the browser
        return response

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['page_title'] = 'Connexion'
        return context


class TwoFactorView(FormView):
    """Second step: the password was right, the account asks for a code."""
    template_name = 'accounts/two_factor.html'
    form_class = TwoFactorForm
    extra_context = {'page_title': 'Vérification'}

    def dispatch(self, request, *args, **kwargs):
        self.account, self.pending = services.pending_login(request)
        if self.account is None:
            messages.info(request, 'Reconnectez-vous pour continuer.')
            return redirect('accounts:login')
        return super().dispatch(request, *args, **kwargs)

    def form_valid(self, form):
        code = form.cleaned_data['code']
        if not totp.attempt_allowed(self.account):
            form.add_error('code', 'Trop de codes erronés. Réessayez dans quelques minutes.')
            return self.form_invalid(form)
        if not (totp.verify(self.account, code) or totp.use_recovery_code(self.account, code)):
            record_login_failure(self.request)
            form.add_error('code', 'Code incorrect ou déjà utilisé.')
            return self.form_invalid(form)
        totp.clear_attempts(self.account)
        self.request.session.pop(services.PENDING, None)
        login(self.request, self.account, backend=self.pending['backend'])
        if not self.pending['remember']:
            self.request.session.set_expiry(0)
        return redirect(self.pending['next'])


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


@method_decorator(rate_limit('password-reset', max_requests=5, period=900), name='dispatch')
class ForgotPasswordView(FormView):
    template_name = 'accounts/forgot_password.html'
    form_class = ForgotPasswordForm
    success_url = reverse_lazy('accounts:login')
    extra_context = {'page_title': 'Mot de passe oublié'}

    def form_valid(self, form):
        services.request_reset(form.cleaned_data['email'], self.request)
        messages.success(self.request, 'Si un compte existe avec cette adresse, un lien valable 15 minutes vient d’être envoyé.')
        return super().form_valid(form)


@method_decorator(rate_limit('password-reset-code', max_requests=10, period=900), name='dispatch')
@method_decorator(never_cache, name='dispatch')
class ResetPasswordView(FormView):
    template_name = 'accounts/reset_password.html'
    form_class = ResetPasswordForm
    extra_context = {'page_title': 'Réinitialiser le mot de passe'}

    def dispatch(self, request, *args, **kwargs):
        self.reset_code = PasswordResetCode.objects.select_related('user').filter(code=kwargs['code']).first()
        self.code_valid = bool(self.reset_code and self.reset_code.is_valid and self.reset_code.user.is_active)
        if not self.code_valid and request.method == 'POST':
            return self.get(request, *args, **kwargs)
        return super().dispatch(request, *args, **kwargs)

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs['user'] = self.reset_code.user if self.code_valid else User()
        return kwargs

    def form_valid(self, form):
        with transaction.atomic():
            # Conditional update: a link opened twice changes the password once.
            if not PasswordResetCode.objects.filter(
                    pk=self.reset_code.pk, is_used=False, expires_at__gt=timezone.now()).update(is_used=True):
                messages.error(self.request, 'Ce lien n’est plus valable.')
                return redirect('accounts:forgot_password')
            user = form.save(commit=False)
            user.must_change_password = False
            user.save(update_fields=['password', 'must_change_password'])
            end_sessions(user)
        messages.success(self.request, 'Mot de passe réinitialisé. Connectez-vous avec le nouveau.')
        return redirect('accounts:login')

    def get_context_data(self, **kwargs):
        return super().get_context_data(code_valid=self.code_valid, **kwargs)
