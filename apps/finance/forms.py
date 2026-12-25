"""
Finance Forms - Create/Edit invoices, proformas with line items and client management
"""

from django import forms
from django.forms import inlineformset_factory, BaseInlineFormSet
from django.utils import timezone
from datetime import timedelta
from .models import Invoice, InvoiceLineItem, Payment, ExternalTransaction
from apps.finance.models import Proforma
from apps.finance.models import ProformaLineItem
from apps.clients.models import Client
from apps.projects.models import Project
from .ohada import OHADA_ACCOUNTS

VALID_ACCOUNT_CODES = {code for code, _label in OHADA_ACCOUNTS.values()} | {'101', '108', '164', '401', '16'}


class ClientChoiceField(forms.ModelChoiceField):
    """Custom field to allow creating new clients on the fly"""
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.queryset = Client.objects.all().order_by('name')


# Hauteur standardisée (h-10 = 40px) pour aligner Input et Select
TAILWIND_TEXT_INPUT = (
    'h-10 w-full min-w-0 rounded-lg border border-slate-300 px-3 py-2 text-sm '
    'text-slate-900 placeholder-slate-400 transition focus:border-blue-500 '
    'focus:ring-2 focus:ring-blue-200 focus:outline-none'
)

TAILWIND_SELECT = (
    'h-10 w-full min-w-0 rounded-lg border border-slate-300 px-3 py-2 text-sm '
    'text-slate-900 transition focus:border-blue-500 focus:ring-2 focus:ring-blue-200 '
    'focus:outline-none appearance-none bg-white pr-10'
)

# Le checkbox garde sa taille native (h-4 w-4) pour rester proportionnel au texte
TAILWIND_CHECKBOX = (
    'h-4 w-4 rounded border-slate-300 text-blue-600 transition '
    'focus:ring-2 focus:ring-blue-200'
)

# Le textarea n'a pas de hauteur fixe (h-10) mais utilise le min-h pour la cohérence
TAILWIND_TEXTAREA = (
    'w-full rounded-lg border border-slate-300 px-3 py-2 text-sm '
    'text-slate-900 placeholder-slate-400 transition focus:border-blue-500 '
    'focus:ring-2 focus:ring-blue-200 focus:outline-none resize-vertical min-h-[100px]'
)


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
        fields = ['libelle', 'quantity', 'unit_price', 'discount_percent', 'order']
        widgets = {
            'libelle': forms.TextInput(attrs={
                'class': TAILWIND_TEXT_INPUT,
                'placeholder': 'Libellé de la ligne'
            }),
            'quantity': forms.NumberInput(attrs={
                'class': TAILWIND_TEXT_INPUT,
                'placeholder': 'Quantité',
                'step': '1'
            }),
            'unit_price': forms.NumberInput(attrs={
                'class': TAILWIND_TEXT_INPUT,
                'placeholder': '0',
                'step': '1'
            }),
            'discount_percent': forms.NumberInput(attrs={
                'class': TAILWIND_TEXT_INPUT,
                'placeholder': '0',
                'step': '1',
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
        fields = ['libelle', 'quantity', 'unit_price', 'discount_percent', 'order']
        widgets = {
            'libelle': forms.TextInput(attrs={
                'class': TAILWIND_TEXT_INPUT,
                'placeholder': 'Libellé de la ligne'
            }),
            'quantity': forms.NumberInput(attrs={
                'class': TAILWIND_TEXT_INPUT,
                'placeholder': 'Quantité',
                'step': '1'
            }),
            'unit_price': forms.NumberInput(attrs={
                'class': TAILWIND_TEXT_INPUT,
                'placeholder': '0',
                'step': '1'
            }),
            'discount_percent': forms.NumberInput(attrs={
                'class': TAILWIND_TEXT_INPUT,
                'placeholder': '0',
                'step': '1',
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
    
    project = forms.ModelChoiceField(
        queryset=Project.objects.all().order_by('name'),
        widget=forms.Select(attrs={'class': TAILWIND_SELECT}),
        required=False,
        label='Projet lié'
    )
    
    class Meta:
        model = Invoice
        fields = [
            'client', 'project', 'tax_rate', 'receivable_account_code',
            'revenue_account_code', 'tax_account_code', 'due_date', 'notes'
        ]
        widgets = {
            'tax_rate': forms.NumberInput(attrs={
                'class': TAILWIND_TEXT_INPUT,
                'placeholder': 'Taux TVA %',
                'step': '0.01',
            }),
            'receivable_account_code': forms.TextInput(attrs={
                'class': TAILWIND_TEXT_INPUT,
                'placeholder': '411'
            }),
            'revenue_account_code': forms.TextInput(attrs={
                'class': TAILWIND_TEXT_INPUT,
                'placeholder': '706'
            }),
            'tax_account_code': forms.TextInput(attrs={
                'class': TAILWIND_TEXT_INPUT,
                'placeholder': '443'
            }),
            'due_date': forms.DateInput(format='%Y-%m-%d', attrs={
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
        self.fields['client'].required = False
        self.fields['receivable_account_code'].required = False
        self.fields['revenue_account_code'].required = False
        self.fields['tax_account_code'].required = False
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
        for field in ('receivable_account_code', 'revenue_account_code', 'tax_account_code'):
            code = cleaned_data.get(field)
            if code and code not in VALID_ACCOUNT_CODES:
                self.add_error(field, 'Code comptable SYSCOHADA invalide.')
        
        return cleaned_data


class ProformaForm(forms.ModelForm):
    """Form for creating/editing proformas"""
    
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

    project = forms.ModelChoiceField(
        queryset=Project.objects.all().order_by('name'),
        widget=forms.Select(attrs={'class': TAILWIND_SELECT}),
        required=False,
        label='Projet lié'
    )
    
    class Meta:
        model = Proforma
        fields = [
            'client', 'project', 'tax_rate', 'expiry_date',
            'receivable_account_code', 'revenue_account_code', 'tax_account_code',
            'description', 'notes'
        ]
        widgets = {
            'tax_rate': forms.NumberInput(attrs={
                'class': TAILWIND_TEXT_INPUT,
                'placeholder': 'Taux TVA %',
                'step': '0.01',
            }),
            'expiry_date': forms.DateInput(format='%Y-%m-%d', attrs={
                'class': TAILWIND_TEXT_INPUT,
                'type': 'date'
            }),
            'receivable_account_code': forms.TextInput(attrs={
                'class': TAILWIND_TEXT_INPUT,
                'placeholder': '411'
            }),
            'revenue_account_code': forms.TextInput(attrs={
                'class': TAILWIND_TEXT_INPUT,
                'placeholder': '706'
            }),
            'tax_account_code': forms.TextInput(attrs={
                'class': TAILWIND_TEXT_INPUT,
                'placeholder': '443'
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
        self.fields['client'].required = False
        self.fields['receivable_account_code'].required = False
        self.fields['revenue_account_code'].required = False
        self.fields['tax_account_code'].required = False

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
        for field in ('receivable_account_code', 'revenue_account_code', 'tax_account_code'):
            code = cleaned_data.get(field)
            if code and code not in VALID_ACCOUNT_CODES:
                self.add_error(field, 'Code comptable SYSCOHADA invalide.')

        if create_new_client and not cleaned_data.get('client_email'):
            raise forms.ValidationError("L'email du client est requis pour créer un nouveau client.")
        
        return cleaned_data


class OriginalCurrencyMixin:
    """Form side of ``OriginalCurrency``: USD amount or original amount, one is required."""
    date_field = ''

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['amount'].required = False
        self.fields['amount'].label = 'Montant (USD)'
        self.fields['original_currency'].required = False

    def clean(self):
        data = super().clean() or self.cleaned_data
        currency = data.get('original_currency') or 'USD'
        data['original_currency'] = currency
        on = data.get(self.date_field)
        if currency == 'USD':
            data['original_amount'] = None
            if data.get('amount') is None and 'amount' not in self.errors:
                self.add_error('amount', 'Ce champ est obligatoire.')
        elif not data.get('original_amount'):
            if 'original_amount' not in self.errors:
                self.add_error('original_amount', f'Indiquez le montant en {currency}.')
        elif on:
            self.instance.original_currency = currency
            self.instance.original_amount = data['original_amount']
            try:
                data['amount'] = self.instance.convert(on)
            except forms.ValidationError as error:
                self.add_error('original_currency', error)
            else:
                if data['amount'] <= 0:
                    self.add_error('original_amount', 'Ce montant vaut moins de 0,01 USD.')
        return data

    def save(self, commit=True):
        if self.instance.original_currency == 'USD':
            self.instance.exchange_rate = 1
        return super().save(commit)


class PaymentForm(OriginalCurrencyMixin, forms.ModelForm):
    date_field = 'payment_date'

    """Form for recording payments"""
    
    class Meta:
        model = Payment
        fields = ['amount', 'original_currency', 'original_amount', 'payment_method', 'payment_date', 'debit_account_code', 'credit_account_code', 'reference', 'notes']
        widgets = {
            'amount': forms.NumberInput(attrs={
                'class': 'form-control',
                'step': '0.01',
                'placeholder': 'Montant'
            }),
            'original_currency': forms.Select(attrs={'class': 'form-control'}),
            'original_amount': forms.NumberInput(attrs={'class': 'form-control', 'step': '0.01'}),
            'payment_method': forms.Select(attrs={'class': 'form-control'}),
            'payment_date': forms.DateInput(format='%Y-%m-%d', attrs={
                'class': 'form-control',
                'type': 'date'
            }),
            'debit_account_code': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': '521'
            }),
            'credit_account_code': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': '411'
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


class ExternalTransactionForm(forms.ModelForm):
    """Form for external money entries"""

    class Meta:
        model = ExternalTransaction
        fields = [
            'description', 'amount', 'paid_amount', 'transaction_type', 'category',
            'status', 'counterparty_name', 'reference', 'ohada_account_code',
            'ohada_account_label', 'transaction_date', 'due_date', 'paid_date',
            'recurrence', 'notes',
        ]
        widgets = {
            'description': forms.TextInput(attrs={
                'class': TAILWIND_TEXT_INPUT,
                'placeholder': 'Ex: Apport capital, remboursement emprunt',
            }),
            'amount': forms.NumberInput(attrs={
                'class': TAILWIND_TEXT_INPUT,
                'placeholder': '0.00',
                'step': '0.01',
            }),
            'paid_amount': forms.NumberInput(attrs={
                'class': TAILWIND_TEXT_INPUT,
                'placeholder': '0.00',
                'step': '0.01',
            }),
            'transaction_type': forms.Select(attrs={'class': TAILWIND_SELECT}),
            'category': forms.Select(attrs={'class': TAILWIND_SELECT}),
            'status': forms.Select(attrs={'class': TAILWIND_SELECT}),
            'counterparty_name': forms.TextInput(attrs={
                'class': TAILWIND_TEXT_INPUT,
                'placeholder': 'Nom du fournisseur, débiteur ou créancier',
            }),
            'reference': forms.TextInput(attrs={
                'class': TAILWIND_TEXT_INPUT,
                'placeholder': 'Facture, contrat, reçu...',
            }),
            'ohada_account_code': forms.TextInput(attrs={
                'class': TAILWIND_TEXT_INPUT,
                'placeholder': 'Ex: 101 (Capital), 164 (Emprunt)',
            }),
            'ohada_account_label': forms.TextInput(attrs={
                'class': TAILWIND_TEXT_INPUT,
                'placeholder': 'Libellé du compte OHADA',
            }),
            'transaction_date': forms.DateInput(format='%Y-%m-%d', attrs={
                'class': TAILWIND_TEXT_INPUT,
                'type': 'date',
            }),
            'due_date': forms.DateInput(format='%Y-%m-%d', attrs={
                'class': TAILWIND_TEXT_INPUT,
                'type': 'date',
            }),
            'paid_date': forms.DateInput(format='%Y-%m-%d', attrs={
                'class': TAILWIND_TEXT_INPUT,
                'type': 'date',
            }),
            'recurrence': forms.Select(attrs={'class': TAILWIND_SELECT}),
            'notes': forms.Textarea(attrs={
                'class': TAILWIND_TEXTAREA,
                'placeholder': 'Notes optionnelles',
            }),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['ohada_account_code'].required = False
        self.fields['ohada_account_label'].required = False

    def clean(self):
        cleaned_data = super().clean()
        category = cleaned_data.get('category')
        ohada_code = cleaned_data.get('ohada_account_code')
        ohada_label = cleaned_data.get('ohada_account_label')

        if category and not ohada_code:
            from apps.finance.ohada import OHADA_ACCOUNTS, account_label
            mapping = {
                'capital': ('101', 'Capital social'),
                'loan': ('164', 'Emprunts'),
                'donation': ('752', 'Dons et libéralités'),
                'grant': ('741', "Subventions d'exploitation"),
                'other_income': ('771', 'Autres produits'),
                'receivable': ('411', 'Clients'),
                'receivable_payment': ('411', 'Clients'),
                'supplier_invoice': ('401', 'Fournisseurs'),
                'subscription': ('628', 'Services extérieurs'),
                'debt': ('164', 'Emprunts'),
                'debt_payment': ('164', 'Emprunts'),
                'owners_draw': ('108', 'Compte courant'),
                'loan_repayment': ('164', 'Emprunts'),
                'other': ('471', 'Compte d\'attente'),
            }
            code, label = mapping.get(category, ('', ''))
            cleaned_data['ohada_account_code'] = code
            cleaned_data['ohada_account_label'] = label
        elif ohada_code and not ohada_label:
            from apps.finance.ohada import account_label
            cleaned_data['ohada_account_label'] = account_label(ohada_code) or ''

        if cleaned_data.get('paid_amount') and cleaned_data.get('amount'):
            if cleaned_data['paid_amount'] > cleaned_data['amount']:
                self.add_error('paid_amount', 'Le montant payé ne peut pas dépasser le montant total.')

        return cleaned_data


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
    extra=0,
    can_delete=True,
    min_num=1,
    validate_min=True
)

ProformaLineItemFormSet = inlineformset_factory(
    Proforma,
    ProformaLineItem,
    form=ProformaLineItemForm,
    formset=BaseDocumentLineItemFormSet,
    extra=0,
    can_delete=True,
    min_num=1,
    validate_min=True
)
