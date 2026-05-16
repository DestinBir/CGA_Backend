from django import forms
from website.models import NewsletterSubscription, Contact, Quote, Feedback, JobApplication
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


class JobApplicationForm(forms.ModelForm):
    """
    Formulaire public pour candidatures emploi et stage.
    """
    SERVICE_POLE_CHOICES = [
        ('', 'Choisir un pôle'),
        ('CODEGA', 'CODEGA: Développement & Ingénierie'),
        ('CGA DESIGN', 'CGA DESIGN: Création Graphique & Multimédia'),
        ('FORMATION', 'Éducation & Formation'),
        ('CGA NETWORK', 'CGA NETWORK: Réseaux & Sécurité'),
        ('ADMIN', 'Administration / Support'),
    ]

    service_pole = forms.ChoiceField(choices=SERVICE_POLE_CHOICES, required=False)

    class Meta:
        model = JobApplication
        fields = [
            'application_type', 'full_name', 'email', 'phone', 'desired_position',
            'service_pole', 'experience_level', 'availability_date', 'portfolio_url',
            'linkedin_url', 'cover_letter', 'cv'
        ]
        widgets = {
            'application_type': forms.Select(attrs={
                'class': 'w-full px-4 py-3 border-2 border-gray-200 rounded-lg focus:border-cga-gold focus:outline-none transition-colors duration-300'
            }),
            'full_name': forms.TextInput(attrs={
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
            'desired_position': forms.TextInput(attrs={
                'class': 'w-full px-4 py-3 border-2 border-gray-200 rounded-lg focus:border-cga-gold focus:outline-none transition-colors duration-300',
                'placeholder': 'Développeur Django, designer, technicien réseau...'
            }),
            'service_pole': forms.Select(attrs={
                'class': 'w-full px-4 py-3 border-2 border-gray-200 rounded-lg focus:border-cga-gold focus:outline-none transition-colors duration-300'
            }),
            'experience_level': forms.Select(attrs={
                'class': 'w-full px-4 py-3 border-2 border-gray-200 rounded-lg focus:border-cga-gold focus:outline-none transition-colors duration-300'
            }),
            'availability_date': forms.DateInput(attrs={
                'class': 'w-full px-4 py-3 border-2 border-gray-200 rounded-lg focus:border-cga-gold focus:outline-none transition-colors duration-300',
                'type': 'date'
            }),
            'portfolio_url': forms.URLInput(attrs={
                'class': 'w-full px-4 py-3 border-2 border-gray-200 rounded-lg focus:border-cga-gold focus:outline-none transition-colors duration-300',
                'placeholder': 'https://...'
            }),
            'linkedin_url': forms.URLInput(attrs={
                'class': 'w-full px-4 py-3 border-2 border-gray-200 rounded-lg focus:border-cga-gold focus:outline-none transition-colors duration-300',
                'placeholder': 'https://linkedin.com/in/...'
            }),
            'cover_letter': forms.Textarea(attrs={
                'class': 'w-full px-4 py-3 border-2 border-gray-200 rounded-lg focus:border-cga-gold focus:outline-none transition-colors duration-300',
                'rows': 6,
                'placeholder': 'Présentez votre profil, vos réalisations et ce que vous souhaitez construire avec CGA.'
            }),
            'cv': forms.FileInput(attrs={
                'class': 'w-full px-4 py-3 border-2 border-gray-200 rounded-lg focus:border-cga-gold focus:outline-none transition-colors duration-300'
            }),
        }
        labels = {
            'application_type': 'Type de candidature',
            'full_name': 'Nom complet',
            'email': 'Email',
            'phone': 'Téléphone',
            'desired_position': 'Poste ou domaine souhaité',
            'service_pole': 'Pôle',
            'experience_level': 'Niveau',
            'availability_date': 'Date de disponibilité',
            'portfolio_url': 'Portfolio',
            'linkedin_url': 'LinkedIn',
            'cover_letter': 'Motivation',
            'cv': 'CV',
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
