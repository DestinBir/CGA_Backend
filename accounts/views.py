from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.views import LoginView as DjangoLoginView, PasswordChangeView as DjangoPasswordChangeView
from django.contrib.auth.mixins import LoginRequiredMixin
from django.contrib.auth import login
from django.views.generic import TemplateView, UpdateView, FormView
from django.urls import reverse_lazy, reverse
from django.contrib import messages
from .forms import LoginForm, ProfileEditForm, ForgotPasswordForm, ResetPasswordForm
from .models import User, PasswordResetCode

class LoginView(DjangoLoginView):
    template_name = 'accounts/login.html'
    form_class = LoginForm
    redirect_authenticated_user = True
    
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

    def form_valid(self, form):
        email = form.cleaned_data['email']
        try:
            user = User.objects.get(email=email)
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
                send_email_async(subject, [email], html_message=message.replace('\n', '<br>'), from_email='noreply@codegrowthalive.com')
            except Exception:
                pass
            messages.success(self.request, f'Un code de vérification a été envoyé à {email}')
        except User.DoesNotExist:
            messages.success(self.request, f'Si un compte existe avec {email}, un code de vérification a été envoyé.')
        return super().form_valid(form)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['page_title'] = 'Mot de passe oublié'
        return context


class ResetPasswordView(FormView):
    template_name = 'accounts/reset_password.html'
    form_class = ResetPasswordForm

    def dispatch(self, request, *args, **kwargs):
        self.reset_code = get_object_or_404(PasswordResetCode, code=self.kwargs['code'], is_used=False)
        return super().dispatch(request, *args, **kwargs)

    def form_valid(self, form):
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
