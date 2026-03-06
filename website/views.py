from django.shortcuts import render, redirect, get_object_or_404
from django.views.generic import TemplateView, DetailView, FormView
from django.contrib import messages
from django.utils.translation import gettext_lazy as _, activate
from django.urls import reverse_lazy
from django.core.mail import send_mail
from django.conf import settings
from django.conf import settings as django_settings
from django.utils import translation
from services.models import Service
from projects.models import Project
from website.models import HomePage, Testimonial, TeamMember, Contact, Quote, SiteSettings, Partner, LegalPage
from accounts.models import User
from .forms import ContactForm, NewsletterForm, QuoteForm

class HomeView(TemplateView):
    template_name =  'website/home.html'
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['page_title'] = 'CGA - Code, Growth Alive'
        context['homepage'] = HomePage.objects.filter(is_active=True).first()
        context['services'] = Service.objects.filter(is_active=True).order_by('order')[:6]
        context['testimonials'] = Testimonial.objects.filter(is_featured=True)[:3]
        context['recent_projects'] = Project.objects.filter(status='completed')[:3]
        context['partners'] = Partner.objects.filter(is_featured=True).order_by('order')
        
        # Get site settings for statistics
        site_settings = SiteSettings.get_settings()
        context['clients_count'] = site_settings.clients_count
        context['projects_count'] = site_settings.projects_completed
        context['team_count'] = site_settings.team_members_count
        context['years_experience'] = site_settings.years_experience
        
        return context

class AboutView(TemplateView):
    template_name = 'website/about.html'
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['page_title'] = _('À Propos')
        context['team_members'] = TeamMember.objects.filter(is_active=True)
        context['core_team'] = User.objects.filter(is_core_team=True, is_active=True).order_by('display_order', 'first_name')
        context['partners'] = Partner.objects.filter(is_featured=True).order_by('order')
        
        # Get site settings for statistics
        site_settings = SiteSettings.get_settings()
        context['services_count'] = site_settings.services_count
        context['projects_count'] = site_settings.projects_completed
        context['clients_count'] = site_settings.clients_count
        context['years_experience'] = site_settings.years_experience
        
        return context

class ServicesView(TemplateView):
    template_name = 'website/services.html'
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['page_title'] = _('Nos Services')
        context['services'] = Service.objects.filter(is_active=True).order_by('order', 'name_fr')
        context['testimonials'] = Testimonial.objects.filter(is_featured=True)[:2]
        context['partners'] = Partner.objects.filter(is_featured=True).order_by('order')
        return context

class ServiceDetailView(DetailView):
    model = Service
    template_name = 'website/service_detail.html'
    context_object_name = 'service'
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['page_title'] = self.object.name_fr
        return context

class AIView(TemplateView):
    template_name = 'website/ai.html'
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['page_title'] = _('Intelligence Artificielle & Data Science')
        return context

class ContactView(FormView):
    template_name = 'website/contact.html'
    form_class = ContactForm
    success_url = reverse_lazy('website:contact')
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['page_title'] = _('Contact')
        return context
    
    def form_valid(self, form):
        # Sauvegarder le contact dans le système interne
        contact = form.save()
        
        messages.success(self.request, _('Votre message a été enregistré avec succès. Notre équipe vous contactera bientôt.'))
        return super().form_valid(form)


class QuoteView(FormView):
    template_name = 'website/quote.html'
    form_class = QuoteForm
    success_url = reverse_lazy('website:quote')
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['page_title'] = _('Demande de Devis')
        context['services'] = Service.objects.filter(is_active=True)
        return context
    
    def form_valid(self, form):
        # Sauvegarder la demande de devis
        quote = form.save()
        
        messages.success(
            self.request, 
            _('Votre demande de devis a été enregistrée avec succès. Nous vous contacterons dans les plus brefs délais.')
        )
        return super().form_valid(form)

class NewsletterSubscribeView(FormView):
    form_class = NewsletterForm
    success_url = reverse_lazy('website:home')
    
    def form_valid(self, form):
        form.save()
        messages.success(self.request, _('Merci de vous être abonné à notre newsletter!'))
        return super().form_valid(form)

class ChangeLanguageView(TemplateView):
    def get(self, request, *args, **kwargs):
        language = kwargs.get('language', 'fr')
        
        # Vérifier que la langue est supportée
        supported_languages = [lang[0] for lang in django_settings.LANGUAGES]
        if language not in supported_languages:
            language = django_settings.LANGUAGE_CODE
        
        # Activer la langue
        translation.activate(language)
        
        # Sauvegarder dans la session avec la bonne clé
        request.session[translation.LANGUAGE_SESSION_KEY] = language
        
        # Créer la réponse de redirection
        next_url = request.META.get('HTTP_REFERER', '/')
        response = redirect(next_url)
        
        # Définir le cookie de langue
        response.set_cookie(
            django_settings.LANGUAGE_COOKIE_NAME,
            language,
            max_age=django_settings.LANGUAGE_COOKIE_AGE,
            path=django_settings.LANGUAGE_COOKIE_PATH,
            domain=django_settings.LANGUAGE_COOKIE_DOMAIN,
            secure=django_settings.LANGUAGE_COOKIE_SECURE,
            httponly=django_settings.LANGUAGE_COOKIE_HTTPONLY,
            samesite=django_settings.LANGUAGE_COOKIE_SAMESITE,
        )
        
        return response


class LegalPageView(DetailView):
    """
    Vue pour afficher les pages légales (Mentions légales, CGU, Politique de confidentialité, Statuts, etc.)
    """
    model = LegalPage
    template_name = 'website/legal.html'
    context_object_name = 'page'
    slug_field = 'slug'
    slug_url_kwarg = 'slug'
    
    def get_queryset(self):
        return LegalPage.objects.filter(is_active=True)
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        page = self.get_object()
        if self.request.LANGUAGE_CODE == 'fr':
            context['page_title'] = page.title_fr
        else:
            context['page_title'] = page.title_en
        return context

