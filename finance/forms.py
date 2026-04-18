"""
Finance Forms - Create/Edit invoices, proformas with line items and client management
"""

from django import forms
from django.forms import inlineformset_factory, modelformset_factory
from .models import Invoice, InvoiceLineItem, Payment
from finance.proforma import Proforma
from finance.models import ProformaLineItem
from clients.models import Client


class ClientChoiceField(forms.ModelChoiceField):
    """Custom field to allow creating new clients on the fly"""
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.queryset = Client.objects.all().order_by('name')


class QuickClientCreationForm(forms.ModelForm):
    """Form to quickly create a client if it doesn't exist"""
    
    class Meta:
        model = Client
        fields = ['name', 'email', 'phone', 'contact_person', 'client_type']
        widgets = {
            'name': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Nom du client'}),
            'email': forms.EmailInput(attrs={'class': 'form-control', 'placeholder': 'Email'}),
            'phone': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Téléphone'}),
            'contact_person': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Personne de contact'}),
            'client_type': forms.Select(attrs={'class': 'form-control'}),
        }


class InvoiceLineItemForm(forms.ModelForm):
    """Form for invoice line items"""
    
    class Meta:
        model = InvoiceLineItem
        fields = ['libelle', 'description', 'quantity', 'unit', 'unit_price', 'discount_percent', 'order']
        widgets = {
            'libelle': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'Description/Libellé'
            }),
            'description': forms.Textarea(attrs={
                'class': 'form-control',
                'rows': 2,
                'placeholder': 'Description détaillée (optionnel)'
            }),
            'quantity': forms.NumberInput(attrs={
                'class': 'form-control',
                'placeholder': 'Quantité',
                'step': '0.01'
            }),
            'unit_price': forms.NumberInput(attrs={
                'class': 'form-control',
                'placeholder': 'Prix unitaire',
                'step': '0.01'
            }),
            'discount_percent': forms.NumberInput(attrs={
                'class': 'form-control',
                'placeholder': 'Remise %',
                'step': '0.01'
            }),
            'order': forms.NumberInput(attrs={
                'class': 'form-control',
                'placeholder': 'Ordre'
            }),
        }


class ProformaLineItemForm(forms.ModelForm):
    """Form for proforma line items"""
    
    class Meta:
        model = ProformaLineItem
        fields = ['libelle', 'description', 'quantity', 'unit', 'unit_price', 'discount_percent', 'order']
        widgets = {
            'libelle': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'Description/Libellé'
            }),
            'description': forms.Textarea(attrs={
                'class': 'form-control',
                'rows': 2,
                'placeholder': 'Description détaillée (optionnel)'
            }),
            'quantity': forms.NumberInput(attrs={
                'class': 'form-control',
                'placeholder': 'Quantité',
                'step': '0.01'
            }),
            'unit_price': forms.NumberInput(attrs={
                'class': 'form-control',
                'placeholder': 'Prix unitaire',
                'step': '0.01'
            }),
            'discount_percent': forms.NumberInput(attrs={
                'class': 'form-control',
                'placeholder': 'Remise %',
                'step': '0.01'
            }),
            'order': forms.NumberInput(attrs={
                'class': 'form-control',
                'placeholder': 'Ordre'
            }),
        }


class InvoiceForm(forms.ModelForm):
    """Form for creating/editing invoices"""
    
    # Client selection with option to create new
    client = forms.ModelChoiceField(
        queryset=Client.objects.all().order_by('name'),
        widget=forms.Select(attrs={'class': 'form-control'}),
        label='Client'
    )
    
    create_new_client = forms.BooleanField(
        required=False,
        label='Créer un nouveau client?',
        widget=forms.CheckboxInput(attrs={'class': 'form-check-input'})
    )
    
    client_name = forms.CharField(
        required=False,
        label='Nom du client',
        widget=forms.TextInput(attrs={
            'class': 'form-control',
            'placeholder': 'Nom du client'
        })
    )
    
    client_email = forms.EmailField(
        required=False,
        label='Email',
        widget=forms.EmailInput(attrs={
            'class': 'form-control',
            'placeholder': 'Email du client'
        })
    )
    
    client_phone = forms.CharField(
        required=False,
        label='Téléphone',
        widget=forms.TextInput(attrs={
            'class': 'form-control',
            'placeholder': 'Téléphone'
        })
    )
    
    class Meta:
        model = Invoice
        fields = ['client', 'project', 'tax_rate', 'due_date', 'notes']
        widgets = {
            'project': forms.Select(attrs={'class': 'form-control'}),
            'tax_rate': forms.NumberInput(attrs={
                'class': 'form-control',
                'placeholder': 'Taux TVA %',
                'step': '0.01',
                'value': '0'
            }),
            'due_date': forms.DateInput(attrs={
                'class': 'form-control',
                'type': 'date'
            }),
            'notes': forms.Textarea(attrs={
                'class': 'form-control',
                'rows': 3,
                'placeholder': 'Notes/Conditions'
            }),
        }
    
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['project'].required = False
        self.fields['client'].required = False
    
    def clean(self):
        cleaned_data = super().clean()
        create_new_client = cleaned_data.get('create_new_client')
        client = cleaned_data.get('client')
        client_name = cleaned_data.get('client_name')
        
        if not create_new_client and not client:
            raise forms.ValidationError('Please select an existing client or create a new one.')
        
        if create_new_client and not client_name:
            raise forms.ValidationError('Client name is required if creating a new client.')
        
        return cleaned_data


class ProformaForm(forms.ModelForm):
    """Form for creating/editing proformas"""
    
    # Client selection with option to create new
    client = forms.ModelChoiceField(
        queryset=Client.objects.all().order_by('name'),
        widget=forms.Select(attrs={'class': 'form-control'}),
        required=False,
        label='Client'
    )
    
    create_new_client = forms.BooleanField(
        required=False,
        label='Créer un nouveau client?',
        widget=forms.CheckboxInput(attrs={'class': 'form-check-input'})
    )
    
    client_name = forms.CharField(
        required=False,
        label='Nom du client',
        widget=forms.TextInput(attrs={
            'class': 'form-control',
            'placeholder': 'Nom du client'
        })
    )
    
    client_email = forms.EmailField(
        required=False,
        label='Email',
        widget=forms.EmailInput(attrs={
            'class': 'form-control',
            'placeholder': 'Email du client'
        })
    )
    
    client_phone = forms.CharField(
        required=False,
        label='Téléphone',
        widget=forms.TextInput(attrs={
            'class': 'form-control',
            'placeholder': 'Téléphone'
        })
    )
    
    class Meta:
        model = Proforma
        fields = ['client', 'project', 'tax_rate', 'expiry_date', 'currency', 'notes']
        widgets = {
            'project': forms.Select(attrs={'class': 'form-control'}),
            'tax_rate': forms.NumberInput(attrs={
                'class': 'form-control',
                'placeholder': 'Taux TVA %',
                'step': '0.01',
                'value': '0'
            }),
            'expiry_date': forms.DateInput(attrs={
                'class': 'form-control',
                'type': 'date'
            }),
            'currency': forms.Select(attrs={'class': 'form-control'}),
            'notes': forms.Textarea(attrs={
                'class': 'form-control',
                'rows': 3,
                'placeholder': 'Conditions générales'
            }),
        }
    
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['project'].required = False
    
    def clean(self):
        cleaned_data = super().clean()
        create_new_client = cleaned_data.get('create_new_client')
        client = cleaned_data.get('client')
        client_name = cleaned_data.get('client_name')
        
        if not create_new_client and not client:
            raise forms.ValidationError('Please select an existing client or create a new one.')
        
        if create_new_client and not client_name:
            raise forms.ValidationError('Client name is required if creating a new client.')
        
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


# Formsets for inline editing of line items
InvoiceLineItemFormSet = inlineformset_factory(
    Invoice,
    InvoiceLineItem,
    form=InvoiceLineItemForm,
    extra=1,  # Show 1 extra empty form
    can_delete=True
)

ProformaLineItemFormSet = inlineformset_factory(
    Proforma,
    ProformaLineItem,
    form=ProformaLineItemForm,
    extra=1,  # Show 1 extra empty form
    can_delete=True
)
