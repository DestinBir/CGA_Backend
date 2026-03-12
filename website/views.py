from django.shortcuts import render, redirect, get_object_or_404
from django.views.generic import TemplateView, DetailView, FormView, ListView
from django.contrib import messages
from django.urls import reverse_lazy
from django.core.mail import send_mail
from django.conf import settings
from django.conf import settings as django_settings
from services.models import Service
from projects.models import Project
from website.models import (
    HomePage, Testimonial, TeamMember, Contact, Quote, SiteSettings,
    Partner, LegalPage, Technology, PortfolioProject,
)
from accounts.models import User
from .forms import ContactForm, NewsletterForm, QuoteForm


class HomeView(TemplateView):
    template_name = 'website/home.html'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['page_title'] = 'CGA - Code, Growth Alive'
        context['homepage'] = HomePage.objects.filter(is_active=True).first()
        context['services'] = Service.objects.filter(is_active=True).order_by('order')[:6]
        context['testimonials'] = Testimonial.objects.filter(is_featured=True)[:3]
        context['recent_projects'] = Project.objects.filter(status='completed')[:3]
        context['partners'] = Partner.objects.filter(is_featured=True).order_by('order')
        context['technologies'] = Technology.objects.filter(is_active=True).order_by('category', 'order', 'name')
        context['featured_portfolio'] = PortfolioProject.objects.filter(is_active=True, is_featured=True).order_by('order')[:6]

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
        context['page_title'] = 'À Propos'
        context['team_members'] = TeamMember.objects.filter(is_active=True)
        context['core_team'] = User.objects.filter(is_core_team=True, is_active=True).order_by('display_order', 'first_name')
        context['partners'] = Partner.objects.filter(is_featured=True).order_by('order')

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
        context['page_title'] = 'Nos Services'
        services = Service.objects.filter(is_active=True).prefetch_related('features').order_by('order', 'name_fr')
        context['services'] = services

        # Group by category for tab navigation
        from collections import defaultdict
        by_cat = defaultdict(list)
        for s in services:
            by_cat[s.get_category_display()].append(s)
        context['services_by_category'] = dict(by_cat)
        context['categories'] = list(by_cat.keys())

        context['testimonials'] = Testimonial.objects.filter(is_featured=True)[:2]
        return context


class ServiceDetailView(DetailView):
    model = Service
    template_name = 'website/service_detail.html'
    context_object_name = 'service'

    def get_queryset(self):
        return Service.objects.filter(is_active=True).prefetch_related('features')

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['page_title'] = self.object.name_fr
        context['related_services'] = Service.objects.filter(
            is_active=True, category=self.object.category
        ).exclude(pk=self.object.pk)[:3]
        context['related_projects'] = PortfolioProject.objects.filter(
            is_active=True, service=self.object
        )[:4]
        return context


class PortfolioView(TemplateView):
    template_name = 'website/portfolio.html'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['page_title'] = 'Portfolio — Nos Réalisations'
        category = self.request.GET.get('category', '')
        projects = PortfolioProject.objects.filter(is_active=True).prefetch_related('technologies', 'team_members')
        if category:
            projects = projects.filter(category=category)
        context['projects'] = projects.order_by('-is_featured', 'order', '-year')
        context['categories'] = PortfolioProject.CATEGORY_CHOICES
        context['active_category'] = category

        site_settings = SiteSettings.get_settings()
        context['projects_count'] = site_settings.projects_completed
        context['clients_count'] = site_settings.clients_count
        return context


class PortfolioProjectDetailView(DetailView):
    model = PortfolioProject
    template_name = 'website/portfolio_detail.html'
    context_object_name = 'project'

    def get_queryset(self):
        return PortfolioProject.objects.filter(is_active=True).prefetch_related('technologies', 'team_members')

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['page_title'] = self.object.title_fr
        context['related'] = PortfolioProject.objects.filter(
            is_active=True, category=self.object.category
        ).exclude(pk=self.object.pk)[:3]
        return context


class TeamMemberDetailView(DetailView):
    model = User
    template_name = 'website/team_member.html'
    context_object_name = 'member'
    slug_field = 'slug'
    slug_url_kwarg = 'slug'

    def get_queryset(self):
        return User.objects.filter(is_core_team=True, is_active=True)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        member = self.object
        context['page_title'] = member.get_full_name() or member.username
        context['member_projects'] = PortfolioProject.objects.filter(
            is_active=True, team_members=member
        ).order_by('-year')
        context['other_members'] = User.objects.filter(
            is_core_team=True, is_active=True
        ).exclude(pk=member.pk).order_by('display_order')[:4]
        return context


class AIView(TemplateView):
    template_name = 'website/ai.html'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['page_title'] = 'Intelligence Artificielle & Data Science'
        return context


class ContactView(FormView):
    template_name = 'website/contact.html'
    form_class = ContactForm
    success_url = reverse_lazy('website:contact')

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['page_title'] = 'Contact'
        return context

    def form_valid(self, form):
        contact = form.save()
        messages.success(self.request, 'Votre message a été enregistré avec succès. Notre équipe vous contactera bientôt.')
        return super().form_valid(form)


class QuoteView(FormView):
    template_name = 'website/quote.html'
    form_class = QuoteForm
    success_url = reverse_lazy('website:quote')

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['page_title'] = 'Demande de Devis'
        context['services'] = Service.objects.filter(is_active=True)
        return context

    def form_valid(self, form):
        quote = form.save()
        messages.success(self.request,
            'Votre demande de devis a été enregistrée avec succès. Nous vous contacterons dans les plus brefs délais.')
        return super().form_valid(form)


class NewsletterSubscribeView(FormView):
    form_class = NewsletterForm
    success_url = reverse_lazy('website:home')

    def form_valid(self, form):
        form.save()
        messages.success(self.request, 'Merci de vous être abonné à notre newsletter!')
        return super().form_valid(form)


class LegalPageView(DetailView):
    model = LegalPage
    template_name = 'website/legal.html'
    context_object_name = 'page'
    slug_field = 'slug'
    slug_url_kwarg = 'slug'

    def get_queryset(self):
        return LegalPage.objects.filter(is_active=True)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['page_title'] = self.object.title_fr
        return context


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
        context['page_title'] = 'À Propos'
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
        context['page_title'] = 'Nos Services'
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
        context['page_title'] = 'Intelligence Artificielle & Data Science'
        return context

class ContactView(FormView):
    template_name = 'website/contact.html'
    form_class = ContactForm
    success_url = reverse_lazy('website:contact')
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['page_title'] = 'Contact'
        return context
    
    def form_valid(self, form):
        # Sauvegarder le contact dans le système interne
        contact = form.save()
        
        messages.success(self.request, 'Votre message a été enregistré avec succès. Notre équipe vous contactera bientôt.')
        return super().form_valid(form)


class QuoteView(FormView):
    template_name = 'website/quote.html'
    form_class = QuoteForm
    success_url = reverse_lazy('website:quote')
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['page_title'] = 'Demande de Devis'
        context['services'] = Service.objects.filter(is_active=True)
        return context
    
    def form_valid(self, form):
        # Sauvegarder la demande de devis
        quote = form.save()
        
        messages.success(
            self.request, 
            'Votre demande de devis a été enregistrée avec succès. Nous vous contacterons dans les plus brefs délais.'
        )
        return super().form_valid(form)

class NewsletterSubscribeView(FormView):
    form_class = NewsletterForm
    success_url = reverse_lazy('website:home')
    
    def form_valid(self, form):
        form.save()
        messages.success(self.request, 'Merci de vous être abonné à notre newsletter!')
        return super().form_valid(form)

# Remove the ChangeLanguageView - no longer needed
# class ChangeLanguageView removed...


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
        context['page_title'] = page.title_fr
        return context

