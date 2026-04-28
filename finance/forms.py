"""
Finance Forms - Create/Edit invoices, proformas with line items and client management
"""

from django import forms
from django.forms import inlineformset_factory, BaseInlineFormSet
from django.utils import timezone
from datetime import timedelta
from .models import Invoice, InvoiceLineItem, Payment
from finance.models import Proforma
from finance.models import ProformaLineItem
from clients.models import Client


class ClientChoiceField(forms.ModelChoiceField):
    """Custom field to allow creating new clients on the fly"""
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.queryset = Client.objects.all().order_by('name')


TAILWIND_TEXT_INPUT = 'w-full rounded-lg border border-slate-300 px-3 py-2 text-sm text-slate-900 placeholder-slate-400 transition focus:border-blue-500 focus:ring-2 focus:ring-blue-200 focus:outline-none'
TAILWIND_SELECT = 'w-full rounded-lg border border-slate-300 px-3 py-2 text-sm text-slate-900 transition focus:border-blue-500 focus:ring-2 focus:ring-blue-200 focus:outline-none appearance-none bg-white pr-10'
TAILWIND_CHECKBOX = 'rounded border-slate-300 text-blue-600 transition focus:ring-2 focus:ring-blue-200'
TAILWIND_TEXTAREA = 'w-full rounded-lg border border-slate-300 px-3 py-2 text-sm text-slate-900 placeholder-slate-400 transition focus:border-blue-500 focus:ring-2 focus:ring-blue-200 focus:outline-none resize-vertical min-h-[100px]'


class QuickClientCreationForm(forms.ModelForm):
    """Form to quickly create a client if it doesn't exist"""
    
    class Meta:
        model = Client
        fields = ['name', 'email', 'phone', 'contact_person', 'client_type']
        widgets = {
            'name': forms.TextInput(attrs={'class': TAILWIND_TEXT_INPUT, 'placeholder': 'Nom du client'}),
            'email': forms.EmailInput(attrs={'class': TAILWIND_TEXT_INPUT, 'placeholder': 'Email'}),
            'phone': forms.TextInput(attrs={'class': TAILWIND_TEXT_INPUT, 'placeholder': 'Téléphone'}),
            'contact_person': forms.TextInput(attrs={'class': TAILWIND_TEXT_INPUT, 'placeholder': 'Personne de contact'}),
            'client_type': forms.Select(attrs={'class': TAILWIND_SELECT}),
        }


class InvoiceLineItemForm(forms.ModelForm):
    """Form for invoice line items"""
    
    class Meta:
        model = InvoiceLineItem
        fields = ['libelle', 'description', 'quantity', 'unit', 'unit_price', 'discount_percent', 'order']
        widgets = {
            'libelle': forms.TextInput(attrs={
                'class': TAILWIND_TEXT_INPUT,
                'placeholder': 'Description/Libellé'
            }),
            'description': forms.Textarea(attrs={
                'class': TAILWIND_TEXTAREA,
                'placeholder': 'Description détaillée (optionnel)'
            }),
            'quantity': forms.NumberInput(attrs={
                'class': TAILWIND_TEXT_INPUT,
                'placeholder': 'Quantité',
                'step': '0.01'
            }),
            'unit': forms.Select(attrs={
                'class': TAILWIND_SELECT
            }),
            'unit_price': forms.NumberInput(attrs={
                'class': TAILWIND_TEXT_INPUT,
                'placeholder': '0.00',
                'step': '0.01'
            }),
            'discount_percent': forms.NumberInput(attrs={
                'class': TAILWIND_TEXT_INPUT,
                'placeholder': '0',
                'step': '0.01',
                'value': '0'
            }),
            'order': forms.NumberInput(attrs={
                'class': TAILWIND_TEXT_INPUT,
                'placeholder': '1',
                'step': '1'
            }),
        }


class ProformaLineItemForm(forms.ModelForm):
    """Form for proforma line items"""
    
    class Meta:
        model = ProformaLineItem
        fields = ['libelle', 'description', 'quantity', 'unit', 'unit_price', 'discount_percent', 'order']
        widgets = {
            'libelle': forms.TextInput(attrs={
                'class': TAILWIND_TEXT_INPUT,
                'placeholder': 'Description/Libellé'
            }),
            'description': forms.Textarea(attrs={
                'class': TAILWIND_TEXTAREA,
                'placeholder': 'Description détaillée (optionnel)'
            }),
            'quantity': forms.NumberInput(attrs={
                'class': TAILWIND_TEXT_INPUT,
                'placeholder': 'Quantité',
                'step': '0.01'
            }),
            'unit': forms.Select(attrs={
                'class': TAILWIND_SELECT
            }),
            'unit_price': forms.NumberInput(attrs={
                'class': TAILWIND_TEXT_INPUT,
                'placeholder': '0.00',
                'step': '0.01'
            }),
            'discount_percent': forms.NumberInput(attrs={
                'class': TAILWIND_TEXT_INPUT,
                'placeholder': '0',
                'step': '0.01',
                'value': '0'
            }),
            'order': forms.NumberInput(attrs={
                'class': TAILWIND_TEXT_INPUT,
                'placeholder': '1',
                'step': '1'
            }),
        }


class InvoiceForm(forms.ModelForm):
    """Form for creating/editing invoices"""
    
    # Client selection with option to create new
    client = forms.ModelChoiceField(
        queryset=Client.objects.all().order_by('name'),
        widget=forms.Select(attrs={'class': TAILWIND_SELECT}),
        required=False,
        label='Client'
    )
    
    create_new_client = forms.BooleanField(
        required=False,
        label='Créer un nouveau client?',
        widget=forms.CheckboxInput(attrs={'class': TAILWIND_CHECKBOX})
    )
    
    client_name = forms.CharField(
        required=False,
        label='Nom du client',
        widget=forms.TextInput(attrs={
            'class': TAILWIND_TEXT_INPUT,
            'placeholder': 'Nom du client'
        })
    )
    
    client_email = forms.EmailField(
        required=False,
        label='Email',
        widget=forms.EmailInput(attrs={
            'class': TAILWIND_TEXT_INPUT,
            'placeholder': 'Email du client'
        })
    )
    
    client_phone = forms.CharField(
        required=False,
        label='Téléphone',
        widget=forms.TextInput(attrs={
            'class': TAILWIND_TEXT_INPUT,
            'placeholder': 'Téléphone'
        })
    )
    
    class Meta:
        model = Invoice
        fields = ['client', 'project', 'tax_rate', 'due_date', 'notes']
        widgets = {
            'project': forms.Select(attrs={'class': TAILWIND_SELECT}),
            'tax_rate': forms.NumberInput(attrs={
                'class': TAILWIND_TEXT_INPUT,
                'placeholder': 'Taux TVA %',
                'step': '0.01',
                'value': '0'
            }),
            'due_date': forms.DateInput(attrs={
                'class': TAILWIND_TEXT_INPUT,
                'type': 'date'
            }),
            'notes': forms.Textarea(attrs={
                'class': TAILWIND_TEXTAREA,
                'placeholder': 'Notes/Conditions'
            }),
        }
    
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['project'].required = False
        self.fields['client'].required = False
        if not self.instance.pk and not self.initial.get('due_date'):
            self.fields['due_date'].initial = timezone.now().date() + timedelta(days=30)
    
    def clean(self):
        cleaned_data = super().clean()
        create_new_client = cleaned_data.get('create_new_client')
        client = cleaned_data.get('client')
        client_name = cleaned_data.get('client_name')
        
        if not create_new_client and not client:
            raise forms.ValidationError('Please select an existing client or create a new one.')
        
        if create_new_client and not client_name:
            raise forms.ValidationError('Client name is required if creating a new client.')

        if create_new_client and not cleaned_data.get('client_email'):
            raise forms.ValidationError("L'email du client est requis pour créer un nouveau client.")
        
        return cleaned_data


class ProformaForm(forms.ModelForm):
    """Form for creating/editing proformas"""

    CURRENCY_CHOICES = [
        ('USD', 'USD'),
        ('EUR', 'EUR'),
        ('CDF', 'CDF'),
    ]
    
    # Client selection with option to create new
    client = forms.ModelChoiceField(
        queryset=Client.objects.all().order_by('name'),
        widget=forms.Select(attrs={'class': TAILWIND_SELECT}),
        required=False,
        label='Client'
    )
    
    create_new_client = forms.BooleanField(
        required=False,
        label='Créer un nouveau client?',
        widget=forms.CheckboxInput(attrs={'class': TAILWIND_CHECKBOX})
    )
    
    client_name = forms.CharField(
        required=False,
        label='Nom du client',
        widget=forms.TextInput(attrs={
            'class': TAILWIND_TEXT_INPUT,
            'placeholder': 'Nom du client'
        })
    )
    
    client_email = forms.EmailField(
        required=False,
        label='Email',
        widget=forms.EmailInput(attrs={
            'class': TAILWIND_TEXT_INPUT,
            'placeholder': 'Email du client'
        })
    )
    
    client_phone = forms.CharField(
        required=False,
        label='Téléphone',
        widget=forms.TextInput(attrs={
            'class': TAILWIND_TEXT_INPUT,
            'placeholder': 'Téléphone'
        })
    )

    currency = forms.ChoiceField(
        choices=CURRENCY_CHOICES,
        widget=forms.Select(attrs={'class': TAILWIND_SELECT}),
        initial='USD'
    )
    
    class Meta:
        model = Proforma
        fields = ['client', 'project', 'tax_rate', 'expiry_date', 'currency', 'description', 'notes']
        widgets = {
            'project': forms.Select(attrs={'class': TAILWIND_SELECT}),
            'tax_rate': forms.NumberInput(attrs={
                'class': TAILWIND_TEXT_INPUT,
                'placeholder': 'Taux TVA %',
                'step': '0.01',
                'value': '0'
            }),
            'expiry_date': forms.DateInput(attrs={
                'class': TAILWIND_TEXT_INPUT,
                'type': 'date'
            }),
            'description': forms.Textarea(attrs={
                'class': TAILWIND_TEXTAREA,
                'placeholder': 'Résumé du périmètre ou du service'
            }),
            'notes': forms.Textarea(attrs={
                'class': TAILWIND_TEXTAREA,
                'placeholder': 'Conditions générales'
            }),
        }
    
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['project'].required = False
        self.fields['client'].required = False

        if not self.instance.pk and not self.initial.get('expiry_date'):
            self.fields['expiry_date'].initial = timezone.now().date() + timedelta(days=15)
    
    def clean(self):
        cleaned_data = super().clean()
        create_new_client = cleaned_data.get('create_new_client')
        client = cleaned_data.get('client')
        client_name = cleaned_data.get('client_name')
        
        if not create_new_client and not client:
            raise forms.ValidationError('Please select an existing client or create a new one.')
        
        if create_new_client and not client_name:
            raise forms.ValidationError('Client name is required if creating a new client.')

        if create_new_client and not cleaned_data.get('client_email'):
            raise forms.ValidationError("L'email du client est requis pour créer un nouveau client.")
        
        return cleaned_data


class PaymentForm(forms.ModelForm):
    """Form for recording payments"""
    
    class Meta:
        model = Payment
        fields = ['amount', 'payment_method', 'payment_date', 'reference', 'notes']
        widgets = {
            'amount': forms.NumberInput(attrs={
                'class': 'form-control',
                'step': '0.01',
                'placeholder': 'Montant'
            }),
            'payment_method': forms.Select(attrs={'class': 'form-control'}),
            'payment_date': forms.DateInput(attrs={
                'class': 'form-control',
                'type': 'date'
            }),
            'reference': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'Numéro de référence'
            }),
            'notes': forms.Textarea(attrs={
                'class': 'form-control',
                'rows': 2,
                'placeholder': 'Notes'
            }),
        }


class BaseDocumentLineItemFormSet(BaseInlineFormSet):
    """Require at least one non-deleted line item."""

    def clean(self):
        super().clean()

        active_forms = []
        for form in self.forms:
            if not hasattr(form, 'cleaned_data'):
                continue
            if form.cleaned_data.get('DELETE'):
                continue
            if not form.cleaned_data:
                continue
            if form.cleaned_data.get('libelle') and form.cleaned_data.get('unit_price') is not None:
                active_forms.append(form)

        if not active_forms:
            raise forms.ValidationError('Ajoutez au moins une ligne pour ce document.')


# Formsets for inline editing of line items
InvoiceLineItemFormSet = inlineformset_factory(
    Invoice,
    InvoiceLineItem,
    form=InvoiceLineItemForm,
    formset=BaseDocumentLineItemFormSet,
    extra=1,  # Show 1 extra empty form
    can_delete=True,
    min_num=1,
    validate_min=True
)

ProformaLineItemFormSet = inlineformset_factory(
    Proforma,
    ProformaLineItem,
    form=ProformaLineItemForm,
    formset=BaseDocumentLineItemFormSet,
    extra=1,  # Show 1 extra empty form
    can_delete=True,
    min_num=1,
    validate_min=True
)
