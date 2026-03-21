from django import forms
from website.models import NewsletterSubscription, Contact, Quote, Feedback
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
            'name': 'Nom complet',
            'email': 'Adresse email',
            'phone': 'Téléphone',
            'subject': 'Sujet',
            'message': 'Message',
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
            'company_name': 'Nom de l\'entreprise',
            'contact_name': 'Nom du contact',
            'email': 'Email',
            'phone': 'Téléphone',
            'service': 'Service souhaité',
            'project_title': 'Titre du projet',
            'project_description': 'Description du projet',
            'budget_range': 'Budget estimé',
            'deadline': 'Date limite souhaitée',
            'requirements': 'Exigences spécifiques',
            'attachments': 'Documents joints (optionnel)',
        }

class NewsletterForm(forms.ModelForm):
    class Meta:
        model = NewsletterSubscription
        fields = ['email', 'name']
        widgets = {
            'name': forms.TextInput(attrs={
                'class': 'w-full px-4 py-3 border-2 border-gray-200 rounded-lg focus:border-cga-gold focus:outline-none transition-colors duration-300',
                'placeholder': 'Votre nom (optionnel)'
            }),
            'email': forms.EmailInput(attrs={
                'class': 'w-full px-4 py-3 border-2 border-gray-200 rounded-lg focus:border-cga-gold focus:outline-none transition-colors duration-300',
                'placeholder': 'Votre adresse email'
            }),
        }

    def clean_email(self):
        return (self.cleaned_data['email'] or '').strip().lower()


class FeedbackForm(forms.ModelForm):
    """
    Formulaire de feedback public (avis et évaluation)
    """
    class Meta:
        model = Feedback
        fields = ['name', 'email', 'subject', 'service', 'message', 'rating']
        widgets = {
            'name': forms.TextInput(attrs={
                'class': 'w-full px-4 py-3 border-2 border-gray-200 rounded-lg focus:border-cga-gold focus:outline-none transition-colors duration-300',
                'placeholder': 'Votre nom',
            }),
            'email': forms.EmailInput(attrs={
                'class': 'w-full px-4 py-3 border-2 border-gray-200 rounded-lg focus:border-cga-gold focus:outline-none transition-colors duration-300',
                'placeholder': 'votre.email@exemple.com',
            }),
            'subject': forms.TextInput(attrs={
                'class': 'w-full px-4 py-3 border-2 border-gray-200 rounded-lg focus:border-cga-gold focus:outline-none transition-colors duration-300',
                'placeholder': 'Titre de votre avis',
            }),
            'service': forms.Select(attrs={
                'class': 'w-full px-4 py-3 border-2 border-gray-200 rounded-lg focus:border-cga-gold focus:outline-none transition-colors duration-300',
            }),
            'message': forms.Textarea(attrs={
                'class': 'w-full px-4 py-3 border-2 border-gray-200 rounded-lg focus:border-cga-gold focus:outline-none transition-colors duration-300 resize-none',
                'rows': 6,
                'placeholder': 'Partagez votre expérience...',
            }),
            'rating': forms.RadioSelect(),
        }
        labels = {
            'name': 'Votre nom',
            'email': 'Votre email',
            'subject': 'Titre',
            'service': 'Service concerné (optionnel)',
            'message': 'Votre avis',
            'rating': 'Évaluation',
        }
