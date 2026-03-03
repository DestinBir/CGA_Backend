from django.shortcuts import render, redirect
from django.views.generic import TemplateView, DetailView, FormView
from django.contrib import messages
from django.utils.translation import gettext_lazy as _, activate
from django.urls import reverse_lazy
from django.core.mail import send_mail
from django.conf import settings
from services.models import Service
from website.models import HomePage, Testimonial, TeamMember
from .forms import ContactForm, NewsletterForm

class HomeView(TemplateView):
    template_name =  'website/home.html'
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['page_title'] = 'CGA - Code, Growth Alive'
        context['homepage'] = HomePage.objects.filter(is_active=True).first()
        context['services'] = Service.objects.filter(is_active=True)[:6]
        context['testimonials'] = Testimonial.objects.filter(is_featured=True)[:3]
        return context

class AboutView(TemplateView):
    template_name = 'website/about.html'
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['page_title'] = _('À Propos')
        context['team_members'] = TeamMember.objects.filter(is_active=True)
        return context

class ServicesView(TemplateView):
    template_name = 'website/services.html'
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['page_title'] = _('Nos Services')
        context['services'] = Service.objects.filter(is_active=True)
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
        # Envoyer l'email
        name = form.cleaned_data['name']
        email = form.cleaned_data['email']
        subject = form.cleaned_data['subject']
        message = form.cleaned_data['message']
        
        # Ici vous pouvez envoyer un email ou sauvegarder dans la base
        # send_mail(...)
        
        messages.success(self.request, _('Votre message a été envoyé avec succès. Nous vous répondrons bientôt.'))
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
        if language in ['fr', 'en']:
            activate(language)
            request.session['django_language'] = language
        
        # Rediriger vers la page précédente
        return redirect(request.META.get('HTTP_REFERER', '/'))
