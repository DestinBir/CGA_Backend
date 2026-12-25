from django import forms
from django.utils import timezone

from apps.core.utils.validators import validate_document_size, validate_image_size
from apps.website.models import JobApplication

from .models import CertificateVerification, Internship, Remark, WeeklyReport, Task, Evaluation


FIELD_CLASS = 'w-full px-4 py-2.5 border border-gray-200 rounded-lg bg-white text-sm focus:border-cga-gold focus:outline-none transition-colors'


class RemarkForm(forms.ModelForm):
    class Meta:
        model = Remark
        fields = ['content', 'is_private']
        widgets = {
            'content': forms.Textarea(attrs={
                'class': FIELD_CLASS,
                'rows': 3,
                'placeholder': 'Écrire une remarque...',
            }),
            'is_private': forms.CheckboxInput(attrs={
                'class': 'h-4 w-4 rounded border-gray-300 text-cga-gold focus:ring-cga-gold',
            }),
        }
        labels = {
            'content': '',
            'is_private': 'Remarque privée (visible seulement par le staff)',
        }


class InternshipApplicationForm(forms.ModelForm):
    class Meta:
        model = JobApplication
        fields = [
            'photo', 'first_name', 'last_name', 'email', 'phone', 'country', 'city',
            'university', 'faculty', 'degree', 'graduation_year', 'skills',
            'experience', 'cover_letter', 'availability', 'github_url',
            'linkedin_url', 'portfolio_url', 'cv', 'cover_letter_file',
            'transcript', 'additional_files', 'consent',
        ]
        widgets = {
            'skills': forms.Textarea(attrs={'rows': 3}),
            'experience': forms.Textarea(attrs={'rows': 4}),
            'cover_letter': forms.Textarea(attrs={'rows': 5}),
            'consent': forms.CheckboxInput(attrs={'class': 'h-4 w-4 rounded border-gray-300 text-cga-gold focus:ring-cga-gold'}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for name, field in self.fields.items():
            if name == 'consent':
                continue
            existing = field.widget.attrs.get('class', '')
            field.widget.attrs['class'] = f'{existing} {FIELD_CLASS}'.strip()
        self.fields['photo'].widget.attrs['accept'] = '.jpg,.jpeg,.png,.webp'
        self.fields['cv'].widget.attrs['accept'] = '.pdf,.doc,.docx'
        self.fields['cover_letter_file'].widget.attrs['accept'] = '.pdf,.doc,.docx'
        self.fields['transcript'].widget.attrs['accept'] = '.pdf,.jpg,.jpeg,.png'
        self.fields['additional_files'].widget.attrs['accept'] = '.pdf,.zip,.doc,.docx,.jpg,.jpeg,.png'

    def clean_photo(self):
        photo = self.cleaned_data.get('photo')
        if photo:
            validate_image_size(photo)
        return photo

    def clean_cv(self):
        cv = self.cleaned_data.get('cv')
        if cv:
            if cv.name.rsplit('.', 1)[-1].lower() not in ('pdf', 'doc', 'docx'):
                raise forms.ValidationError('Le CV doit être un fichier PDF, DOC ou DOCX.')
            validate_document_size(cv)
        return cv

    def clean_consent(self):
        consent = self.cleaned_data.get('consent')
        if not consent:
            raise forms.ValidationError('Vous devez accepter le traitement de votre candidature.')
        return consent

    def clean(self):
        cleaned_data = super().clean()
        first_name = (cleaned_data.get('first_name') or '').strip()
        last_name = (cleaned_data.get('last_name') or '').strip()
        if not first_name or not last_name:
            raise forms.ValidationError('Le prénom et le nom sont obligatoires pour une candidature de stage.')
        cleaned_data['full_name'] = f'{first_name} {last_name}'.strip()
        return cleaned_data


class InternshipForm(forms.ModelForm):
    class Meta:
        model = Internship
        fields = [
            'title', 'slug', 'category', 'department', 'cover_image', 'duration',
            'location', 'work_mode', 'available_positions', 'description',
            'responsibilities', 'requirements', 'benefits', 'required_skills',
            'deadline', 'status', 'tags',
        ]
        widgets = {
            'deadline': forms.DateInput(format='%Y-%m-%d', attrs={'type': 'date'}),
            'description': forms.Textarea(attrs={'rows': 5}),
            'responsibilities': forms.Textarea(attrs={'rows': 5}),
            'requirements': forms.Textarea(attrs={'rows': 5}),
            'benefits': forms.Textarea(attrs={'rows': 4}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            field.widget.attrs['class'] = field.widget.attrs.get('class', 'form-control')

    def clean_deadline(self):
        deadline = self.cleaned_data['deadline']
        if deadline < timezone.localdate():
            raise forms.ValidationError('La date limite ne peut pas être dans le passé.')
        return deadline


class CertificateVerificationForm(forms.ModelForm):
    class Meta:
        model = CertificateVerification
        fields = ['query']
        labels = {'query': 'Numéro de certificat ou UUID'}
        widgets = {
            'query': forms.TextInput(attrs={
                'class': FIELD_CLASS,
                'placeholder': 'CGA-INT-2026-0001',
            })
        }


class WeeklyReportForm(forms.ModelForm):
    class Meta:
        model = WeeklyReport
        fields = ['week_start', 'week_end', 'summary', 'completed_tasks', 'blockers', 'next_steps', 'attendance_days']
        widgets = {
            'week_start': forms.DateInput(format='%Y-%m-%d', attrs={'type': 'date'}),
            'week_end': forms.DateInput(format='%Y-%m-%d', attrs={'type': 'date'}),
            'summary': forms.Textarea(attrs={'rows': 4}),
            'completed_tasks': forms.Textarea(attrs={'rows': 4}),
            'blockers': forms.Textarea(attrs={'rows': 3}),
            'next_steps': forms.Textarea(attrs={'rows': 3}),
        }


class TaskForm(forms.ModelForm):
    class Meta:
        model = Task
        fields = ['intern', 'title', 'description', 'status', 'due_date', 'mentor_feedback']
        widgets = {
            'due_date': forms.DateInput(format='%Y-%m-%d', attrs={'type': 'date'}),
            'description': forms.Textarea(attrs={'rows': 3}),
            'mentor_feedback': forms.Textarea(attrs={'rows': 3}),
        }


class EvaluationForm(forms.ModelForm):
    class Meta:
        model = Evaluation
        fields = ['intern', 'mentor', 'title', 'technical_score', 'communication_score', 'autonomy_score', 'feedback', 'recommendation', 'is_final']
        widgets = {
            'feedback': forms.Textarea(attrs={'rows': 4}),
            'recommendation': forms.Textarea(attrs={'rows': 3}),
        }
