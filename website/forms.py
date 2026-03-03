from django import forms
from django.utils.translation import gettext_lazy as _
from website.models import NewsletterSubscription, Contact, Quote
from clients.models import Client

class ContactForm(forms.ModelForm):
    """
    Formulaire de contact interne
    """
    class Meta:
        model = Contact
        fields = ['name', 'email', 'phone', 'subject', 'message']
        widgets = {
            'name': forms.TextInput(attrs={
                'class': 'w-full px-4 py-3 border-2 border-gray-200 rounded-lg focus:border-cga-gold focus:outline-none transition-colors duration-300',
                'placeholder': 'Votre nom complet'
            }),
            'email': forms.EmailInput(attrs={
                'class': 'w-full px-4 py-3 border-2 border-gray-200 rounded-lg focus:border-cga-gold focus:outline-none transition-colors duration-300',
                'placeholder': 'votre@email.com'
            }),
            'phone': forms.TextInput(attrs={
                'class': 'w-full px-4 py-3 border-2 border-gray-200 rounded-lg focus:border-cga-gold focus:outline-none transition-colors duration-300',
                'placeholder': '+243 XXX XXX XXX'
            }),
            'subject': forms.TextInput(attrs={
                'class': 'w-full px-4 py-3 border-2 border-gray-200 rounded-lg focus:border-cga-gold focus:outline-none transition-colors duration-300',
                'placeholder': 'Sujet de votre message'
            }),
            'message': forms.Textarea(attrs={
                'class': 'w-full px-4 py-3 border-2 border-gray-200 rounded-lg focus:border-cga-gold focus:outline-none transition-colors duration-300',
                'rows': 6,
                'placeholder': 'Votre message...'
            }),
        }
        labels = {
            'name': _('Nom complet'),
            'email': _('Adresse email'),
            'phone': _('Téléphone'),
            'subject': _('Sujet'),
            'message': _('Message'),
        }


class QuoteForm(forms.ModelForm):
    """
    Formulaire de demande de devis
    """
    class Meta:
        model = Quote
        fields = [
            'company_name', 'contact_name', 'email', 'phone',
            'service', 'project_title', 'project_description',
            'budget_range', 'deadline', 'requirements', 'attachments'
        ]
        widgets = {
            'company_name': forms.TextInput(attrs={
                'class': 'w-full px-4 py-3 border-2 border-gray-200 rounded-lg focus:border-cga-gold focus:outline-none transition-colors duration-300',
                'placeholder': 'Nom de votre entreprise'
            }),
            'contact_name': forms.TextInput(attrs={
                'class': 'w-full px-4 py-3 border-2 border-gray-200 rounded-lg focus:border-cga-gold focus:outline-none transition-colors duration-300',
                'placeholder': 'Votre nom complet'
            }),
            'email': forms.EmailInput(attrs={
                'class': 'w-full px-4 py-3 border-2 border-gray-200 rounded-lg focus:border-cga-gold focus:outline-none transition-colors duration-300',
                'placeholder': 'email@entreprise.com'
            }),
            'phone': forms.TextInput(attrs={
                'class': 'w-full px-4 py-3 border-2 border-gray-200 rounded-lg focus:border-cga-gold focus:outline-none transition-colors duration-300',
                'placeholder': '+243 XXX XXX XXX'
            }),
            'service': forms.Select(attrs={
                'class': 'w-full px-4 py-3 border-2 border-gray-200 rounded-lg focus:border-cga-gold focus:outline-none transition-colors duration-300'
            }),
            'project_title': forms.TextInput(attrs={
                'class': 'w-full px-4 py-3 border-2 border-gray-200 rounded-lg focus:border-cga-gold focus:outline-none transition-colors duration-300',
                'placeholder': 'Titre de votre projet'
            }),
            'project_description': forms.Textarea(attrs={
                'class': 'w-full px-4 py-3 border-2 border-gray-200 rounded-lg focus:border-cga-gold focus:outline-none transition-colors duration-300',
                'rows': 5,
                'placeholder': 'Décrivez votre projet en détail...'
            }),
            'budget_range': forms.TextInput(attrs={
                'class': 'w-full px-4 py-3 border-2 border-gray-200 rounded-lg focus:border-cga-gold focus:outline-none transition-colors duration-300',
                'placeholder': 'Ex: 5000 - 10000 USD'
            }),
            'deadline': forms.DateInput(attrs={
                'class': 'w-full px-4 py-3 border-2 border-gray-200 rounded-lg focus:border-cga-gold focus:outline-none transition-colors duration-300',
                'type': 'date'
            }),
            'requirements': forms.Textarea(attrs={
                'class': 'w-full px-4 py-3 border-2 border-gray-200 rounded-lg focus:border-cga-gold focus:outline-none transition-colors duration-300',
                'rows': 4,
                'placeholder': 'Exigences techniques ou fonctionnelles spécifiques...'
            }),
            'attachments': forms.FileInput(attrs={
                'class': 'w-full px-4 py-3 border-2 border-gray-200 rounded-lg focus:border-cga-gold focus:outline-none transition-colors duration-300'
            }),
        }
        labels = {
            'company_name': _('Nom de l\'entreprise'),
            'contact_name': _('Nom du contact'),
            'email': _('Email'),
            'phone': _('Téléphone'),
            'service': _('Service souhaité'),
            'project_title': _('Titre du projet'),
            'project_description': _('Description du projet'),
            'budget_range': _('Budget estimé'),
            'deadline': _('Date limite souhaitée'),
            'requirements': _('Exigences spécifiques'),
            'attachments': _('Documents joints (optionnel)'),
        }

class NewsletterForm(forms.ModelForm):
    class Meta:
        model = NewsletterSubscription
        fields = ['email', 'name']
        widgets = {
            'email': forms.EmailInput(attrs={'class': 'form-control', 'placeholder': _('Votre email')}),
            'name': forms.TextInput(attrs={'class': 'form-control', 'placeholder': _('Votre nom (optionnel)')})
        }
