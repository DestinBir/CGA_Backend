from django import forms

from apps.customers.models import Customer
from apps.quotations.models import Quotation, QuotationFile

from .models import ContactMessage


class MultipleFileInput(forms.FileInput):
    allow_multiple_selected = True


class MultipleFileField(forms.FileField):
    def __init__(self, *args, **kwargs):
        kwargs.setdefault('widget', MultipleFileInput())
        super().__init__(*args, **kwargs)

    def clean(self, data, initial=None):
        single_file_clean = super().clean(data, initial)
        if isinstance(data, (list, tuple)):
            return data
        return single_file_clean


class QuoteRequestForm(forms.Form):
    name = forms.CharField(label='Nom complet', max_length=150)
    phone = forms.CharField(label='Téléphone', max_length=30)
    email = forms.EmailField(label='E-mail', required=False)
    company = forms.CharField(label='Société', max_length=150, required=False)
    product = forms.CharField(label='Produit / Prestation', max_length=150)
    quantity = forms.IntegerField(label='Quantité', min_value=1, initial=1)
    description = forms.CharField(label='Décrivez votre besoin', widget=forms.Textarea(attrs={'rows': 4}))
    files = MultipleFileField(
        label='Fichiers (maquette, logo…)', required=False,
        widget=MultipleFileInput(attrs={'class': 'form-control'}),
    )

    def save_quotation(self):
        customer, _ = Customer.objects.get_or_create(
            email=self.cleaned_data['email'] or f'client-{self.cleaned_data["phone"]}@local',
            defaults={
                'name': self.cleaned_data['name'],
                'company': self.cleaned_data['company'],
                'phone': self.cleaned_data['phone'],
            },
        )
        quotation = Quotation.objects.create(
            customer=customer,
            status='draft',
            notes=self.cleaned_data['description'],
        )
        quotation.items.create(
            description=self.cleaned_data['product'],
            quantity=self.cleaned_data['quantity'],
            unit_price=0,
        )
        files = self.cleaned_data.get('files') or []
        if isinstance(files, list):
            for f in files:
                QuotationFile.objects.create(quotation=quotation, file=f)
        elif files:
            QuotationFile.objects.create(quotation=quotation, file=files)
        return quotation


class ContactForm(forms.ModelForm):
    class Meta:
        model = ContactMessage
        fields = ['name', 'email', 'phone', 'subject', 'message']
        widgets = {
            'message': forms.Textarea(attrs={'rows': 5}),
        }
