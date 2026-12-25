from django import forms
from django.contrib.auth.forms import UserCreationForm, UserChangeForm
from apps.clients.models import Client, ClientDocument
from apps.projects.models import Project, ProjectMilestone
from apps.finance.models import Invoice, Payment, Expense
from apps.finance.forms import OriginalCurrencyMixin
from apps.finance.models import Proforma
from apps.dashboard.models import Conversation, Message, Notification
from apps.services.models import Service, ServiceCarousel
from apps.website.models import (
    Partner, HomePage, Testimonial, TeamMember, Technology, PortfolioProject, LegalPage, Newsletter
)
from apps.accounts.models import User
from apps.access.services import can_give_primary_role
from apps.finance.ohada import OHADA_ACCOUNTS

VALID_ACCOUNT_CODES = {code for code, _label in OHADA_ACCOUNTS.values()} | {'101', '108', '164', '401', '16'}

class ClientForm(forms.ModelForm):
    class Meta:
        model = Client
        fields = ['customer_code', 'name', 'client_type', 'industry', 'source',
                  'tax_identification_number', 'email', 'phone', 'address', 'city', 
                  'country', 'website', 'contact_person', 'contact_position', 'assigned_to', 'status', 'notes']
        widgets = {
            'customer_code': forms.TextInput(attrs={'class': 'form-control'}),
            'name': forms.TextInput(attrs={'class': 'form-control'}),
            'client_type': forms.Select(attrs={'class': 'form-control'}),
            'industry': forms.Select(attrs={'class': 'form-control'}),
            'source': forms.Select(attrs={'class': 'form-control'}),
            'tax_identification_number': forms.TextInput(attrs={'class': 'form-control'}),
            'email': forms.EmailInput(attrs={'class': 'form-control'}),
            'phone': forms.TextInput(attrs={'class': 'form-control'}),
            'address': forms.Textarea(attrs={'class': 'form-control', 'rows': 3}),
            'city': forms.TextInput(attrs={'class': 'form-control'}),
            'country': forms.TextInput(attrs={'class': 'form-control'}),
            'website': forms.URLInput(attrs={'class': 'form-control'}),
            'contact_person': forms.TextInput(attrs={'class': 'form-control'}),
            'contact_position': forms.TextInput(attrs={'class': 'form-control'}),
            'assigned_to': forms.Select(attrs={'class': 'form-control'}),
            'status': forms.Select(attrs={'class': 'form-control'}),
            'notes': forms.Textarea(attrs={'class': 'form-control', 'rows': 4}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['assigned_to'].queryset = User.objects.filter(is_core_team=True, is_active=True).order_by('display_order', 'first_name')


class ClientProspectEmailForm(forms.Form):
    subject = forms.CharField(
        max_length=200,
        widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Sujet du message'}),
    )
    message = forms.CharField(
        widget=forms.Textarea(attrs={'class': 'form-control', 'rows': 6, 'placeholder': 'Message au prospect'}),
    )
    assigned_to = forms.ModelChoiceField(
        queryset=User.objects.none(),
        widget=forms.Select(attrs={'class': 'form-control'}),
        label='Assigné à',
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['assigned_to'].queryset = User.objects.filter(is_core_team=True, is_active=True).order_by('display_order', 'first_name')

class ProjectForm(forms.ModelForm):
    class Meta:
        model = Project
        fields = ['project_code', 'name', 'client', 'service', 'description', 'budget',
                  'currency', 'billing_model', 'contract_reference', 'total_expenses', 'progress_percent',
                  'status', 'priority', 'start_date', 'deadline', 'project_manager', 
                  'team_members', 'notes']
        widgets = {
            'project_code': forms.TextInput(attrs={'class': 'form-control'}),
            'name': forms.TextInput(attrs={'class': 'form-control'}),
            'client': forms.Select(attrs={'class': 'form-control'}),
            'service': forms.Select(attrs={'class': 'form-control'}),
            'description': forms.Textarea(attrs={'class': 'form-control', 'rows': 4}),
            'budget': forms.NumberInput(attrs={'class': 'form-control'}),
            'currency': forms.TextInput(attrs={'class': 'form-control'}),
            'billing_model': forms.Select(attrs={'class': 'form-control'}),
            'contract_reference': forms.TextInput(attrs={'class': 'form-control'}),
            'total_expenses': forms.NumberInput(attrs={'class': 'form-control'}),
            'progress_percent': forms.NumberInput(attrs={'class': 'form-control', 'min': 0, 'max': 100}),
            'status': forms.Select(attrs={'class': 'form-control'}),
            'priority': forms.Select(attrs={'class': 'form-control'}),
            'start_date': forms.DateInput(format='%Y-%m-%d', attrs={'class': 'form-control', 'type': 'date'}),
            'deadline': forms.DateInput(format='%Y-%m-%d', attrs={'class': 'form-control', 'type': 'date'}),
            'project_manager': forms.Select(attrs={'class': 'form-control'}),
            'team_members': forms.SelectMultiple(attrs={'class': 'form-control'}),
            'notes': forms.Textarea(attrs={'class': 'form-control', 'rows': 4}),
        }

class InvoiceForm(forms.ModelForm):
    def clean(self):
        cleaned_data = super().clean()
        for field in ('receivable_account_code', 'revenue_account_code', 'tax_account_code'):
            code = cleaned_data.get(field)
            if code and code not in VALID_ACCOUNT_CODES:
                self.add_error(field, 'Code comptable SYSCOHADA invalide.')
        issue_date = cleaned_data.get('issue_date')
        due_date = cleaned_data.get('due_date')
        if issue_date and due_date and due_date < issue_date:
            self.add_error('due_date', "L'échéance doit être postérieure ou égale à la date d'émission.")
        return cleaned_data

    class Meta:
        model = Invoice
        fields = ['client', 'project', 'amount', 'tax_rate', 
                  'accounting_standard', 'receivable_account_code', 'revenue_account_code',
                  'tax_account_code', 'issue_date', 'due_date', 'status', 'notes']
        widgets = {
            'client': forms.Select(attrs={'class': 'form-control'}),
            'project': forms.Select(attrs={'class': 'form-control'}),
            'amount': forms.NumberInput(attrs={'class': 'form-control'}),
            'tax_rate': forms.NumberInput(attrs={'class': 'form-control'}),
            'accounting_standard': forms.TextInput(attrs={'class': 'form-control'}),
            'receivable_account_code': forms.TextInput(attrs={'class': 'form-control'}),
            'revenue_account_code': forms.TextInput(attrs={'class': 'form-control'}),
            'tax_account_code': forms.TextInput(attrs={'class': 'form-control'}),
            'issue_date': forms.DateInput(format='%Y-%m-%d', attrs={'class': 'form-control', 'type': 'date'}),
            'due_date': forms.DateInput(format='%Y-%m-%d', attrs={'class': 'form-control', 'type': 'date'}),
            'status': forms.Select(attrs={'class': 'form-control'}),
            'notes': forms.Textarea(attrs={'class': 'form-control', 'rows': 3}),
        }

class PaymentForm(OriginalCurrencyMixin, forms.ModelForm):
    date_field = 'payment_date'

    def clean(self):
        cleaned_data = super().clean()
        invoice = cleaned_data.get('invoice')
        client = cleaned_data.get('client')
        if invoice and client and invoice.client_id != client.pk:
            self.add_error('client', "Le client doit correspondre à celui de la facture.")
        return cleaned_data

    class Meta:
        model = Payment
        fields = ['client', 'invoice', 'amount', 'original_currency', 'original_amount', 'payment_method', 'payment_date', 
                  'debit_account_code', 'credit_account_code', 'reference', 'notes']
        widgets = {
            'client': forms.Select(attrs={'class': 'form-control'}),
            'invoice': forms.Select(attrs={'class': 'form-control'}),
            'amount': forms.NumberInput(attrs={'class': 'form-control'}),
            'original_currency': forms.Select(attrs={'class': 'form-control'}),
            'original_amount': forms.NumberInput(attrs={'class': 'form-control', 'step': '0.01'}),
            'payment_method': forms.Select(attrs={'class': 'form-control'}),
            'payment_date': forms.DateInput(format='%Y-%m-%d', attrs={'class': 'form-control', 'type': 'date'}),
            'debit_account_code': forms.TextInput(attrs={'class': 'form-control'}),
            'credit_account_code': forms.TextInput(attrs={'class': 'form-control'}),
            'reference': forms.TextInput(attrs={'class': 'form-control'}),
            'notes': forms.Textarea(attrs={'class': 'form-control', 'rows': 3}),
        }

class ExpenseForm(OriginalCurrencyMixin, forms.ModelForm):
    date_field = 'expense_date'

    class Meta:
        model = Expense
        fields = ['category', 'description', 'amount', 'original_currency', 'original_amount', 'expense_date', 'project', 
                  'ohada_account_code', 'receipt', 'notes']
        widgets = {
            'category': forms.Select(attrs={'class': 'form-control'}),
            'description': forms.TextInput(attrs={'class': 'form-control'}),
            'amount': forms.NumberInput(attrs={'class': 'form-control'}),
            'original_currency': forms.Select(attrs={'class': 'form-control'}),
            'original_amount': forms.NumberInput(attrs={'class': 'form-control', 'step': '0.01'}),
            'expense_date': forms.DateInput(format='%Y-%m-%d', attrs={'class': 'form-control', 'type': 'date'}),
            'project': forms.Select(attrs={'class': 'form-control'}),
            'ohada_account_code': forms.TextInput(attrs={'class': 'form-control'}),
            'receipt': forms.FileInput(attrs={'class': 'form-control'}),
            'notes': forms.Textarea(attrs={'class': 'form-control', 'rows': 3}),
        }

class ProformaForm(forms.ModelForm):
    class Meta:
        model = Proforma
        fields = ['client', 'project', 'amount', 'tax_rate', 
                  'currency', 'accounting_standard', 'receivable_account_code',
                  'revenue_account_code', 'tax_account_code', 'issue_date', 'expiry_date',
                  'description', 'status', 'notes']
        widgets = {
            'client': forms.Select(attrs={'class': 'form-control'}),
            'project': forms.Select(attrs={'class': 'form-control'}),
            'amount': forms.NumberInput(attrs={'class': 'form-control'}),
            'tax_rate': forms.NumberInput(attrs={'class': 'form-control'}),
            'currency': forms.TextInput(attrs={'class': 'form-control'}),
            'accounting_standard': forms.TextInput(attrs={'class': 'form-control'}),
            'receivable_account_code': forms.TextInput(attrs={'class': 'form-control'}),
            'revenue_account_code': forms.TextInput(attrs={'class': 'form-control'}),
            'tax_account_code': forms.TextInput(attrs={'class': 'form-control'}),
            'issue_date': forms.DateInput(format='%Y-%m-%d', attrs={'class': 'form-control', 'type': 'date'}),
            'expiry_date': forms.DateInput(format='%Y-%m-%d', attrs={'class': 'form-control', 'type': 'date'}),
            'description': forms.Textarea(attrs={'class': 'form-control', 'rows': 3}),
            'status': forms.Select(attrs={'class': 'form-control'}),
            'notes': forms.Textarea(attrs={'class': 'form-control', 'rows': 3}),
        }

class ServiceForm(forms.ModelForm):
    class Meta:
        model = Service
        fields = ['name', 'slug', 'category', 'description', 'icon', 'image', 'base_price', 'is_active', 'order']
        widgets = {
            'name': forms.TextInput(attrs={'class': 'form-control'}),
            'slug': forms.TextInput(attrs={'class': 'form-control'}),
            'category': forms.Select(attrs={'class': 'form-control'}),
            'description': forms.Textarea(attrs={'class': 'form-control', 'rows': 4}),
            'icon': forms.TextInput(attrs={'class': 'form-control'}),
            'image': forms.FileInput(attrs={'class': 'form-control'}),
            'base_price': forms.NumberInput(attrs={'class': 'form-control'}),
            'is_active': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
            'order': forms.NumberInput(attrs={'class': 'form-control'}),
        }


class ServiceCarouselForm(forms.ModelForm):
    class Meta:
        model = ServiceCarousel
        fields = ['image', 'title', 'description', 'link', 'order', 'is_active']
        widgets = {
            'image': forms.FileInput(attrs={'class': 'form-control'}),
            'title': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Titre'}),
            'description': forms.Textarea(attrs={'class': 'form-control', 'rows': 3, 'placeholder': 'Description'}),
            'link': forms.URLInput(attrs={'class': 'form-control', 'placeholder': 'https://...'}),
            'order': forms.NumberInput(attrs={'class': 'form-control'}),
            'is_active': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
        }


class PartnerForm(forms.ModelForm):
    class Meta:
        model = Partner
        fields = ['name', 'logo', 'website_url', 'description', 'order', 'is_featured']
        widgets = {
            'name': forms.TextInput(attrs={'class': 'form-control'}),
            'logo': forms.FileInput(attrs={'class': 'form-control'}),
            'website_url': forms.URLInput(attrs={'class': 'form-control'}),
            'description': forms.Textarea(attrs={'class': 'form-control', 'rows': 3}),
            'order': forms.NumberInput(attrs={'class': 'form-control'}),
            'is_featured': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
        }


class HomePageForm(forms.ModelForm):
    class Meta:
        model = HomePage
        fields = ['hero_title', 'hero_subtitle', 'hero_image', 'about_title', 'about_text', 'is_active']
        widgets = {
            'hero_title': forms.TextInput(attrs={'class': 'form-control'}),
            'hero_subtitle': forms.Textarea(attrs={'class': 'form-control', 'rows': 4}),
            'hero_image': forms.FileInput(attrs={'class': 'form-control'}),
            'about_title': forms.TextInput(attrs={'class': 'form-control'}),
            'about_text': forms.Textarea(attrs={'class': 'form-control', 'rows': 5}),
            'is_active': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
        }


class TestimonialForm(forms.ModelForm):
    class Meta:
        model = Testimonial
        fields = ['client_name', 'client_company', 'client_position', 'testimonial', 'photo', 'rating', 'is_featured']
        widgets = {
            'client_name': forms.TextInput(attrs={'class': 'form-control'}),
            'client_company': forms.TextInput(attrs={'class': 'form-control'}),
            'client_position': forms.TextInput(attrs={'class': 'form-control'}),
            'testimonial': forms.Textarea(attrs={'class': 'form-control', 'rows': 5}),
            'photo': forms.FileInput(attrs={'class': 'form-control'}),
            'rating': forms.Select(attrs={'class': 'form-control'}),
            'is_featured': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
        }


class CoreTeamMemberForm(forms.ModelForm):
    """Formulaire pour les membres de l'équipe principale (User.is_core_team)"""
    class Meta:
        model = User
        fields = ['first_name', 'last_name', 'email', 'position', 'bio', 'avatar', 'linkedin', 'display_order', 'is_active', 'is_core_team']
        widgets = {
            'first_name': forms.TextInput(attrs={'class': 'form-control'}),
            'last_name': forms.TextInput(attrs={'class': 'form-control'}),
            'email': forms.EmailInput(attrs={'class': 'form-control'}),
            'position': forms.TextInput(attrs={'class': 'form-control'}),
            'bio': forms.Textarea(attrs={'class': 'form-control', 'rows': 4}),
            'avatar': forms.FileInput(attrs={'class': 'form-control'}),
            'linkedin': forms.URLInput(attrs={'class': 'form-control'}),
            'display_order': forms.NumberInput(attrs={'class': 'form-control'}),
            'is_active': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
            'is_core_team': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
        }


class TeamMemberForm(forms.ModelForm):
    class Meta:
        model = TeamMember
        fields = ['name', 'position', 'bio', 'photo', 'email', 'linkedin', 'order', 'is_active']
        widgets = {
            'name': forms.TextInput(attrs={'class': 'form-control'}),
            'position': forms.TextInput(attrs={'class': 'form-control'}),
            'bio': forms.Textarea(attrs={'class': 'form-control', 'rows': 4}),
            'photo': forms.FileInput(attrs={'class': 'form-control'}),
            'email': forms.EmailInput(attrs={'class': 'form-control'}),
            'linkedin': forms.URLInput(attrs={'class': 'form-control'}),
            'order': forms.NumberInput(attrs={'class': 'form-control', 'min': 0}),
            'is_active': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
        }


class TechnologyForm(forms.ModelForm):
    class Meta:
        model = Technology
        fields = ['name', 'icon_class', 'logo_url', 'category', 'color', 'order', 'is_active']
        widgets = {
            'name': forms.TextInput(attrs={'class': 'form-control'}),
            'icon_class': forms.TextInput(attrs={'class': 'form-control'}),
            'logo_url': forms.URLInput(attrs={'class': 'form-control', 'placeholder': 'https://.../logo.svg'}),
            'category': forms.Select(attrs={'class': 'form-control'}),
            'color': forms.TextInput(attrs={'class': 'form-control'}),
            'order': forms.NumberInput(attrs={'class': 'form-control'}),
            'is_active': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
        }


class PortfolioProjectForm(forms.ModelForm):
    class Meta:
        model = PortfolioProject
        fields = [
            'title', 'slug', 'category', 'description', 'image', 'client_name', 'year', 'url',
            'service', 'technologies', 'team_members', 'is_featured', 'order', 'is_active'
        ]
        widgets = {
            'title': forms.TextInput(attrs={'class': 'form-control'}),
            'slug': forms.TextInput(attrs={'class': 'form-control'}),
            'category': forms.Select(attrs={'class': 'form-control'}),
            'description': forms.Textarea(attrs={'class': 'form-control', 'rows': 5}),
            'image': forms.FileInput(attrs={'class': 'form-control'}),
            'client_name': forms.TextInput(attrs={'class': 'form-control'}),
            'year': forms.NumberInput(attrs={'class': 'form-control'}),
            'url': forms.URLInput(attrs={'class': 'form-control'}),
            'service': forms.Select(attrs={'class': 'form-control'}),
            'technologies': forms.SelectMultiple(attrs={'class': 'form-control'}),
            'team_members': forms.SelectMultiple(attrs={'class': 'form-control'}),
            'is_featured': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
            'order': forms.NumberInput(attrs={'class': 'form-control'}),
            'is_active': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
        }


class LegalPageForm(forms.ModelForm):
    class Meta:
        model = LegalPage
        fields = [
            'title', 'slug', 'page_type', 'content', 'company_name', 'company_form',
            'registration_number', 'headquarters_address', 'share_capital',
            'legal_representative', 'is_active'
        ]
        widgets = {
            'title': forms.TextInput(attrs={'class': 'form-control'}),
            'slug': forms.TextInput(attrs={'class': 'form-control'}),
            'page_type': forms.Select(attrs={'class': 'form-control'}),
            'content': forms.Textarea(attrs={'class': 'form-control', 'rows': 8}),
            'company_name': forms.TextInput(attrs={'class': 'form-control'}),
            'company_form': forms.TextInput(attrs={'class': 'form-control'}),
            'registration_number': forms.TextInput(attrs={'class': 'form-control'}),
            'headquarters_address': forms.Textarea(attrs={'class': 'form-control', 'rows': 3}),
            'share_capital': forms.TextInput(attrs={'class': 'form-control'}),
            'legal_representative': forms.TextInput(attrs={'class': 'form-control'}),
            'is_active': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
        }


class UserCreateForm(UserCreationForm):
    """Formulaire de création d'utilisateur"""
    class Meta:
        model = User
        fields = ['username', 'email', 'first_name', 'last_name', 'role', 'phone', 
                  'avatar', 'is_active', 'is_staff']
        widgets = {
            'username': forms.TextInput(attrs={'class': 'form-control'}),
            'email': forms.EmailInput(attrs={'class': 'form-control'}),
            'first_name': forms.TextInput(attrs={'class': 'form-control'}),
            'last_name': forms.TextInput(attrs={'class': 'form-control'}),
            'role': forms.Select(attrs={'class': 'form-control'}),
            'phone': forms.TextInput(attrs={'class': 'form-control'}),
            'avatar': forms.FileInput(attrs={'class': 'form-control'}),
            'is_active': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
            'is_staff': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
        }
    
    def __init__(self, *args, **kwargs):
        self.request = kwargs.pop('request', None)
        super().__init__(*args, **kwargs)
        self.fields['password1'].widget.attrs.update({'class': 'form-control'})
        self.fields['password2'].widget.attrs.update({'class': 'form-control'})

    def clean_role(self):
        role = self.cleaned_data['role']
        if self.request and self.request.user.role != 'admin' and role == 'admin':
            raise forms.ValidationError("Seul un administrateur peut attribuer le rôle administrateur.")
        if self.request and not can_give_primary_role(self.request.user, role):
            raise forms.ValidationError("Ce rôle donne des droits que vous ne possédez pas.")
        return role

    def clean_is_staff(self):
        value = self.cleaned_data['is_staff']
        if self.request and self.request.user.role != 'admin' and value:
            raise forms.ValidationError("Seul un administrateur peut activer l'accès staff.")
        return value

    def save(self, commit=True):
        user = super().save(commit=False)
        user.must_change_password = True
        if commit:
            user.save()
        return user


class UserUpdateForm(forms.ModelForm):
    """Formulaire de modification d'utilisateur"""
    class Meta:
        model = User
        fields = ['username', 'email', 'first_name', 'last_name', 'role', 'phone', 
                  'avatar', 'is_active', 'is_staff', 'is_core_team', 'position', 
                  'bio', 'linkedin', 'instagram', 'facebook', 
                  'twitter', 'github', 'display_order']
        widgets = {
            'username': forms.TextInput(attrs={'class': 'form-control'}),
            'email': forms.EmailInput(attrs={'class': 'form-control'}),
            'first_name': forms.TextInput(attrs={'class': 'form-control'}),
            'last_name': forms.TextInput(attrs={'class': 'form-control'}),
            'role': forms.Select(attrs={'class': 'form-control'}),
            'phone': forms.TextInput(attrs={'class': 'form-control'}),
            'avatar': forms.FileInput(attrs={'class': 'form-control'}),
            'is_active': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
            'is_staff': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
            'is_core_team': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
            'position': forms.TextInput(attrs={'class': 'form-control'}),
            'bio': forms.Textarea(attrs={'class': 'form-control', 'rows': 4}),
            'linkedin': forms.URLInput(attrs={'class': 'form-control'}),
            'instagram': forms.URLInput(attrs={'class': 'form-control'}),
            'facebook': forms.URLInput(attrs={'class': 'form-control'}),
            'twitter': forms.URLInput(attrs={'class': 'form-control'}),
            'github': forms.URLInput(attrs={'class': 'form-control'}),
            'display_order': forms.NumberInput(attrs={'class': 'form-control'}),
        }

    def __init__(self, *args, **kwargs):
        self.request = kwargs.pop('request', None)
        super().__init__(*args, **kwargs)

    def clean(self):
        cleaned_data = super().clean()
        actor = self.request.user if self.request else None
        if actor and actor.role != 'admin':
            if cleaned_data.get('role') == 'admin':
                self.add_error('role', "Seul un administrateur peut attribuer le rôle administrateur.")
            if cleaned_data.get('is_staff'):
                self.add_error('is_staff', "Seul un administrateur peut activer l'accès staff.")
            if self.instance.pk == actor.pk and cleaned_data.get('role') != self.instance.role:
                self.add_error('role', "Vous ne pouvez pas modifier votre propre rôle.")
            elif cleaned_data.get('role') not in (None, self.initial.get('role')) and not can_give_primary_role(actor, cleaned_data['role']):
                self.add_error('role', "Ce rôle donne des droits que vous ne possédez pas.")
        return cleaned_data


class NewsletterForm(forms.ModelForm):
    """Formulaire pour composer et envoyer une newsletter"""
    class Meta:
        model = Newsletter
        fields = ['title', 'subject', 'content_html', 'scheduled_at']
        widgets = {
            'title': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'Titre de la newsletter'
            }),
            'subject': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'Objet du mail (visible dans la boîte de réception)'
            }),
            'content_html': forms.Textarea(attrs={
                'class': 'form-control',
                'rows': 15,
                'placeholder': 'Contenu HTML de la newsletter...'
            }),
            'scheduled_at': forms.DateTimeInput(format='%Y-%m-%dT%H:%M:%S', attrs={
                'class': 'form-control',
                'type': 'datetime-local',
                'step': '1',
                'placeholder': 'Programmer l\'envoi (optionnel)'
            }),
        }

    def clean_scheduled_at(self):
        scheduled_at = self.cleaned_data.get('scheduled_at')
        if scheduled_at:
            from django.utils import timezone

            if timezone.is_naive(scheduled_at):
                scheduled_at = timezone.make_aware(scheduled_at, timezone.get_current_timezone())
        return scheduled_at


class ManualNotificationForm(forms.Form):
    title = forms.CharField(
        label='Titre',
        max_length=200,
        widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Titre visible dans le dashboard'}),
    )
    message = forms.CharField(
        label='Message',
        widget=forms.Textarea(attrs={'class': 'form-control', 'rows': 5, 'placeholder': 'Message interne'}),
    )
    notification_type = forms.ChoiceField(
        label='Type',
        choices=Notification.NOTIFICATION_TYPE,
        initial='general',
        widget=forms.Select(attrs={'class': 'form-control'}),
    )
    link = forms.CharField(
        label='Lien dashboard',
        required=False,
        widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': '/dashboard/...'}),
    )
    roles = forms.MultipleChoiceField(
        label='Rôles destinataires',
        required=False,
        choices=User.ROLE_CHOICES,
        widget=forms.SelectMultiple(attrs={'class': 'form-control'}),
    )
    users = forms.ModelMultipleChoiceField(
        label='Utilisateurs précis',
        required=False,
        queryset=User.objects.none(),
        widget=forms.SelectMultiple(attrs={'class': 'form-control'}),
    )
    send_email = forms.BooleanField(
        label='Envoyer aussi par email',
        required=False,
        widget=forms.CheckboxInput(attrs={'class': 'form-check-input'}),
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['users'].queryset = User.objects.filter(is_active=True).order_by(
            'first_name',
            'last_name',
            'username',
        )

    def clean(self):
        cleaned_data = super().clean()
        if not cleaned_data.get('roles') and not cleaned_data.get('users'):
            raise forms.ValidationError('Sélectionnez au moins un rôle ou un utilisateur destinataire.')
        return cleaned_data


class NotificationForm(forms.ModelForm):
    class Meta:
        model = Notification
        fields = ['title', 'message', 'notification_type', 'link', 'is_read']
        widgets = {
            'title': forms.TextInput(attrs={'class': 'form-control'}),
            'message': forms.Textarea(attrs={'class': 'form-control', 'rows': 4}),
            'notification_type': forms.Select(attrs={'class': 'form-control'}),
            'link': forms.TextInput(attrs={'class': 'form-control'}),
            'is_read': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
        }


class ConversationForm(forms.ModelForm):
    participants = forms.ModelMultipleChoiceField(
        label='Participants',
        queryset=User.objects.filter(is_active=True).order_by('first_name', 'last_name'),
        widget=forms.SelectMultiple(attrs={'class': 'form-control'}),
    )

    class Meta:
        model = Conversation
        fields = ['subject', 'participants']
        widgets = {
            'subject': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Objet de la conversation'}),
        }


class MessageForm(forms.ModelForm):
    class Meta:
        model = Message
        fields = ['body']
        widgets = {
            'body': forms.Textarea(attrs={'class': 'form-control', 'rows': 4, 'placeholder': 'Écrivez votre message...'}),
        }
        labels = {
            'body': 'Message',
        }


from apps.finance.models import Award


class AwardForm(forms.ModelForm):
    class Meta:
        model = Award
        fields = ['title', 'organization', 'award_date', 'description', 'amount', 'category', 'certificate', 'notes', 'is_public']
        widgets = {
            'title': forms.TextInput(attrs={'class': 'w-full rounded-xl border border-slate-200 px-4 py-2.5 text-sm focus:border-blue-500 focus:ring-2 focus:ring-blue-500/20'}),
            'organization': forms.TextInput(attrs={'class': 'w-full rounded-xl border border-slate-200 px-4 py-2.5 text-sm focus:border-blue-500 focus:ring-2 focus:ring-blue-500/20'}),
            'award_date': forms.DateInput(format='%Y-%m-%d', attrs={'type': 'date', 'class': 'w-full rounded-xl border border-slate-200 px-4 py-2.5 text-sm focus:border-blue-500 focus:ring-2 focus:ring-blue-500/20'}),
            'description': forms.Textarea(attrs={'rows': 3, 'class': 'w-full rounded-xl border border-slate-200 px-4 py-2.5 text-sm focus:border-blue-500 focus:ring-2 focus:ring-blue-500/20'}),
            'amount': forms.NumberInput(attrs={'step': '0.01', 'class': 'w-full rounded-xl border border-slate-200 px-4 py-2.5 text-sm focus:border-blue-500 focus:ring-2 focus:ring-blue-500/20'}),
            'category': forms.TextInput(attrs={'class': 'w-full rounded-xl border border-slate-200 px-4 py-2.5 text-sm focus:border-blue-500 focus:ring-2 focus:ring-blue-500/20'}),
            'certificate': forms.FileInput(attrs={'class': 'w-full rounded-xl border border-slate-200 px-4 py-2.5 text-sm focus:border-blue-500 focus:ring-2 focus:ring-blue-500/20'}),
            'notes': forms.Textarea(attrs={'rows': 3, 'class': 'w-full rounded-xl border border-slate-200 px-4 py-2.5 text-sm focus:border-blue-500 focus:ring-2 focus:ring-blue-500/20'}),
        }
