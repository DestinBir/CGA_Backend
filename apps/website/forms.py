from pathlib import Path

from django import forms

from apps.core.utils.validators import validate_file_signature, validate_image_size, validate_public_document
from apps.website.models import NewsletterSubscription, Contact, Quote, Feedback, JobApplication, JobListing
from apps.clients.models import Client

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
            'deadline': forms.DateInput(format='%Y-%m-%d', attrs={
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


    def clean_attachments(self):
        attachments = self.cleaned_data.get('attachments')
        if attachments:
            validate_public_document(attachments)
        return attachments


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
            'photo', 'application_type', 'full_name', 'email', 'phone', 'desired_position',
            'service_pole', 'experience_level', 'availability_date', 'portfolio_url',
            'linkedin_url', 'cover_letter', 'cv'
        ]
        widgets = {
            'photo': forms.FileInput(attrs={
                'class': 'w-full px-4 py-2.5 border border-gray-200 rounded-lg bg-white text-sm focus:border-cga-gold focus:outline-none transition-colors',
                'accept': '.jpg,.jpeg,.png,.webp'
            }),
            'application_type': forms.Select(attrs={
                'class': 'w-full px-4 py-2.5 border border-gray-200 rounded-lg bg-white text-sm focus:border-cga-gold focus:outline-none transition-colors'
            }),
            'full_name': forms.TextInput(attrs={
                'class': 'w-full px-4 py-2.5 border border-gray-200 rounded-lg bg-white text-sm focus:border-cga-gold focus:outline-none transition-colors',
                'placeholder': 'Votre nom complet'
            }),
            'email': forms.EmailInput(attrs={
                'class': 'w-full px-4 py-2.5 border border-gray-200 rounded-lg bg-white text-sm focus:border-cga-gold focus:outline-none transition-colors',
                'placeholder': 'votre@email.com'
            }),
            'phone': forms.TextInput(attrs={
                'class': 'w-full px-4 py-2.5 border border-gray-200 rounded-lg bg-white text-sm focus:border-cga-gold focus:outline-none transition-colors',
                'placeholder': '+243 XXX XXX XXX'
            }),
            'desired_position': forms.TextInput(attrs={
                'class': 'w-full px-4 py-2.5 border border-gray-200 rounded-lg bg-white text-sm focus:border-cga-gold focus:outline-none transition-colors',
                'placeholder': 'Développeur Django, designer, technicien réseau...'
            }),
            'service_pole': forms.Select(attrs={
                'class': 'w-full px-4 py-2.5 border border-gray-200 rounded-lg bg-white text-sm focus:border-cga-gold focus:outline-none transition-colors'
            }),
            'experience_level': forms.Select(attrs={
                'class': 'w-full px-4 py-2.5 border border-gray-200 rounded-lg bg-white text-sm focus:border-cga-gold focus:outline-none transition-colors'
            }),
            'availability_date': forms.DateInput(format='%Y-%m-%d', attrs={
                'class': 'w-full px-4 py-2.5 border border-gray-200 rounded-lg bg-white text-sm focus:border-cga-gold focus:outline-none transition-colors',
                'type': 'date'
            }),
            'portfolio_url': forms.URLInput(attrs={
                'class': 'w-full px-4 py-2.5 border border-gray-200 rounded-lg bg-white text-sm focus:border-cga-gold focus:outline-none transition-colors',
                'placeholder': 'https://...'
            }),
            'linkedin_url': forms.URLInput(attrs={
                'class': 'w-full px-4 py-2.5 border border-gray-200 rounded-lg bg-white text-sm focus:border-cga-gold focus:outline-none transition-colors',
                'placeholder': 'https://linkedin.com/in/...'
            }),
            'cover_letter': forms.Textarea(attrs={
                'class': 'w-full px-4 py-2.5 border border-gray-200 rounded-lg bg-white text-sm focus:border-cga-gold focus:outline-none transition-colors',
                'rows': 5,
                'placeholder': 'Présentez votre profil, vos réalisations et ce que vous souhaitez construire avec CGA.'
            }),
            'cv': forms.FileInput(attrs={
                'class': 'w-full px-4 py-2.5 border border-gray-200 rounded-lg bg-white text-sm focus:border-cga-gold focus:outline-none transition-colors',
                'accept': '.pdf,.doc,.docx'
            })
        }
        labels = {
            'photo': 'Photo de profil',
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
    
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Make all fields optional that have blank=True in the model
        for field_name, field in self.fields.items():
            if self.fields[field_name].required and field_name in ['phone', 'service_pole', 'availability_date', 'portfolio_url', 'linkedin_url', 'cv', 'photo']:
                self.fields[field_name].required = False

    def clean(self):
        cleaned_data = super().clean()
        if not cleaned_data.get('full_name'):
            raise forms.ValidationError('Le nom complet est obligatoire.')
        if cleaned_data.get('application_type') == 'internship':
            raise forms.ValidationError('Les candidatures de stage doivent utiliser le formulaire stage dédié.')
        return cleaned_data

    def clean_photo(self):
        photo = self.cleaned_data.get('photo')
        if photo:
            validate_image_size(photo)
        return photo

    def clean_cv(self):
        cv = self.cleaned_data.get('cv')
        if not cv:
            return cv

        max_size = 5 * 1024 * 1024
        allowed_extensions = {'.pdf', '.doc', '.docx'}
        allowed_content_types = {
            'application/pdf',
            'application/msword',
            'application/vnd.openxmlformats-officedocument.wordprocessingml.document',
        }

        extension = Path(cv.name).suffix.lower()
        content_type = getattr(cv, 'content_type', '')

        if extension not in allowed_extensions:
            raise forms.ValidationError('Le CV doit être un fichier PDF, DOC ou DOCX.')
        if content_type and content_type not in allowed_content_types:
            raise forms.ValidationError('Le type du fichier CV n\'est pas autorisé.')
        if cv.size > max_size:
            raise forms.ValidationError('Le CV ne doit pas dépasser 5 Mo.')
        validate_file_signature(cv)

        return cv


class NewsletterForm(forms.Form):
    name = forms.CharField(
        required=False,
        max_length=200,
        widget=forms.TextInput(attrs={
                'class': 'w-full px-4 py-3 border-2 border-gray-200 rounded-lg focus:border-cga-gold focus:outline-none transition-colors duration-300',
                'placeholder': 'Votre nom (optionnel)'
        }),
    )
    email = forms.EmailField(
        widget=forms.EmailInput(attrs={
                'class': 'w-full px-4 py-3 border-2 border-gray-200 rounded-lg focus:border-cga-gold focus:outline-none transition-colors duration-300',
                'placeholder': 'Votre adresse email'
        }),
    )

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


class JobListingForm(forms.ModelForm):
    """
    Formulaire pour créer/modifier une offre d'emploi
    """
    required_skills = forms.CharField(
        widget=forms.Textarea(attrs={
            'rows': 3,
            'placeholder': 'Ex: Python, Django, PostgreSQL, React, etc.'
        }),
        help_text='Séparez les compétences par des virgules'
    )
    
    benefits = forms.CharField(
        widget=forms.Textarea(attrs={
            'rows': 3,
            'placeholder': 'Ex: Télétravail, Flexible hours, Health insurance'
        }),
        required=False,
        help_text='Avantages offerts (un par ligne)'
    )
    
    class Meta:
        model = JobListing
        fields = [
            'title', 'slug', 'description', 'short_description',
            'job_type', 'experience_level', 'required_skills',
            'service_pole', 'team_size', 'reporting_to',
            'salary_min', 'salary_max', 'salary_currency', 'benefits',
            'location', 'is_remote', 'status', 'contact_email', 'contact_person',
            'deadline'
        ]
        widgets = {
            'title': forms.TextInput(attrs={
                'class': 'w-full px-4 py-3 border-2 border-gray-200 rounded-lg',
                'placeholder': 'Titre du poste'
            }),
            'slug': forms.TextInput(attrs={
                'class': 'w-full px-4 py-3 border-2 border-gray-200 rounded-lg',
                'placeholder': 'url-du-poste'
            }),
            'description': forms.Textarea(attrs={
                'class': 'w-full px-4 py-3 border-2 border-gray-200 rounded-lg',
                'rows': 8,
                'placeholder': 'Description complète du poste'
            }),
            'short_description': forms.Textarea(attrs={
                'class': 'w-full px-4 py-3 border-2 border-gray-200 rounded-lg',
                'rows': 3,
                'placeholder': 'Résumé court pour les listes'
            }),
            'job_type': forms.Select(attrs={
                'class': 'w-full px-4 py-3 border-2 border-gray-200 rounded-lg'
            }),
            'experience_level': forms.Select(attrs={
                'class': 'w-full px-4 py-3 border-2 border-gray-200 rounded-lg'
            }),
            'service_pole': forms.TextInput(attrs={
                'class': 'w-full px-4 py-3 border-2 border-gray-200 rounded-lg',
                'placeholder': 'CODEGA, CGA DESIGN, Formation, etc.'
            }),
            'team_size': forms.TextInput(attrs={
                'class': 'w-full px-4 py-3 border-2 border-gray-200 rounded-lg',
                'placeholder': '3-5 personnes'
            }),
            'reporting_to': forms.TextInput(attrs={
                'class': 'w-full px-4 py-3 border-2 border-gray-200 rounded-lg',
                'placeholder': 'Manager ou responsable'
            }),
            'salary_min': forms.NumberInput(attrs={
                'class': 'w-full px-4 py-3 border-2 border-gray-200 rounded-lg',
                'step': '0.01'
            }),
            'salary_max': forms.NumberInput(attrs={
                'class': 'w-full px-4 py-3 border-2 border-gray-200 rounded-lg',
                'step': '0.01'
            }),
            'salary_currency': forms.TextInput(attrs={
                'class': 'w-full px-4 py-3 border-2 border-gray-200 rounded-lg',
                'value': 'USD'
            }),
            'location': forms.TextInput(attrs={
                'class': 'w-full px-4 py-3 border-2 border-gray-200 rounded-lg',
                'placeholder': 'Bukavu, RDC'
            }),
            'is_remote': forms.CheckboxInput(attrs={
                'class': 'h-4 w-4'
            }),
            'status': forms.Select(attrs={
                'class': 'w-full px-4 py-3 border-2 border-gray-200 rounded-lg'
            }),
            'contact_email': forms.EmailInput(attrs={
                'class': 'w-full px-4 py-3 border-2 border-gray-200 rounded-lg',
                'placeholder': 'hr@cga-group.com'
            }),
            'contact_person': forms.TextInput(attrs={
                'class': 'w-full px-4 py-3 border-2 border-gray-200 rounded-lg',
                'placeholder': 'Nom de la personne de contact'
            }),
            'deadline': forms.DateInput(format='%Y-%m-%d', attrs={
                'class': 'w-full px-4 py-3 border-2 border-gray-200 rounded-lg',
                'type': 'date'
            }),
        }
        labels = {
            'title': 'Titre du poste',
            'slug': 'URL',
            'description': 'Description complète',
            'short_description': 'Description courte',
            'job_type': 'Type de contrat',
            'experience_level': 'Niveau requis',
            'required_skills': 'Compétences requises',
            'service_pole': 'Pôle/Département',
            'team_size': 'Taille de l\'équipe',
            'reporting_to': 'Rattachement',
            'salary_min': 'Salaire minimum',
            'salary_max': 'Salaire maximum',
            'salary_currency': 'Devise',
            'benefits': 'Avantages',
            'location': 'Localisation',
            'is_remote': 'Télétravail possible',
            'status': 'Statut',
            'contact_email': 'Email de contact',
            'contact_person': 'Personne de contact',
            'deadline': 'Date limite de candidature',
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['slug'].required = False

    def clean(self):
        cleaned_data = super().clean()
        salary_min = cleaned_data.get('salary_min')
        salary_max = cleaned_data.get('salary_max')

        if salary_min and salary_max and salary_min > salary_max:
            raise forms.ValidationError('Le salaire minimum ne peut pas dépasser le salaire maximum.')

        return cleaned_data


class JobListingQuestionsForm(forms.Form):
    """
    Form pour gérer les questions personnalisées d'une offre d'emploi
    """
    questions_json = forms.CharField(
        widget=forms.Textarea(attrs={
            'class': 'w-full px-4 py-3 border-2 border-gray-200 rounded-lg font-mono text-sm',
            'rows': 20,
            'placeholder': '{\n  "questions": [\n    {\n      "id": "q1",\n      "text": "Your question?",\n      "type": "text",\n      "required": true,\n      "options": []\n    }\n  ]\n}'
        }),
        required=False,
        label='Questions (JSON)',
        help_text='Format JSON: questions est un tableau avec id, text, type (text/textarea/choice/multiple_choice), required, et options'
    )
    
    def clean_questions_json(self):
        import json
        data = self.cleaned_data.get('questions_json', '')
        if not data:
            return {}
        try:
            parsed = json.loads(data)
        except json.JSONDecodeError:
            raise forms.ValidationError('JSON invalide')
        if not isinstance(parsed, dict) or not isinstance(parsed.get('questions', []), list):
            raise forms.ValidationError('Le format attendu est un objet contenant un tableau « questions ».')
        seen_ids = set()
        for question in parsed.get('questions', []):
            if not isinstance(question, dict):
                raise forms.ValidationError('Chaque question doit être un objet.')
            question_id = question.get('id')
            text = question.get('text')
            question_type = question.get('type')
            if not isinstance(question_id, str) or not question_id.strip() or not isinstance(text, str) or not text.strip():
                raise forms.ValidationError('Chaque question doit avoir un id et un texte non vides.')
            if question_id in seen_ids:
                raise forms.ValidationError('Les identifiants des questions doivent être uniques.')
            seen_ids.add(question_id)
            if question_type not in ('text', 'textarea', 'choice', 'multiple_choice'):
                raise forms.ValidationError('Type invalide. Utilisez: text, textarea, choice ou multiple_choice')
            if not isinstance(question.get('required', False), bool):
                raise forms.ValidationError('Le champ required doit être un booléen.')
            options = question.get('options', [])
            if not isinstance(options, list) or not all(isinstance(option, str) and option.strip() for option in options):
                raise forms.ValidationError('Les options doivent être une liste de textes non vides.')
            if question_type in ('choice', 'multiple_choice') and not options:
                raise forms.ValidationError('Les questions à choix doivent proposer au moins une option.')
        return parsed


def create_application_form_with_questions(job_listing, *args, **kwargs):
    """
    Factory function to create a JobApplicationForm with custom question fields
    based on the job listing's questions
    """
    
    # Start with base form fields
    form_fields = {}
    
    input_class = 'w-full px-4 py-2.5 border border-gray-200 rounded-lg bg-white text-sm focus:border-cga-gold focus:outline-none transition-colors'
    
    # Add question fields from job listing
    if job_listing and job_listing.questions and 'questions' in job_listing.questions:
        for question in job_listing.questions['questions']:
            field_name = f"question_{question['id']}"
            q_type = question.get('type', 'text')
            q_required = question.get('required', False)
            q_text = question.get('text', '')
            
            if q_type == 'text':
                field = forms.CharField(
                    label=q_text,
                    required=q_required,
                    widget=forms.TextInput(attrs={'class': input_class})
                )
            elif q_type == 'textarea':
                field = forms.CharField(
                    label=q_text,
                    required=q_required,
                    widget=forms.Textarea(attrs={
                        'class': input_class,
                        'rows': 4
                    })
                )
            elif q_type == 'choice':
                choices = [(opt, opt) for opt in question.get('options', [])]
                field = forms.ChoiceField(
                    label=q_text,
                    required=q_required,
                    choices=[('', '--- Choisir ---')] + choices,
                    widget=forms.Select(attrs={'class': input_class})
                )
            elif q_type == 'multiple_choice':
                choices = [(opt, opt) for opt in question.get('options', [])]
                field = forms.MultipleChoiceField(
                    label=q_text,
                    required=q_required,
                    choices=choices,
                    widget=forms.CheckboxSelectMultiple(attrs={
                        'class': 'space-y-2'
                    })
                )
            else:
                continue
            
            form_fields[field_name] = field
    
    # Create a new form class dynamically
    DynamicForm = type(
        'DynamicJobApplicationForm',
        (JobApplicationForm,),
        form_fields
    )
    
    return DynamicForm(*args, **kwargs)
