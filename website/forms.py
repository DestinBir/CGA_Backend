from django import forms
from django.utils.translation import gettext_lazy as _
from website.models import NewsletterSubscription
from clients.models import Client

class ContactForm(forms.Form):
    name = forms.CharField(
        max_length=200,
        label=_('Nom'),
        widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': _('Votre nom')})
    )
    email = forms.EmailField(
        label=_('Email'),
        widget=forms.EmailInput(attrs={'class': 'form-control', 'placeholder': _('Votre email')})
    )
    phone = forms.CharField(
        max_length=20,
        label=_('Téléphone'),
        required=False,
        widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': _('Votre téléphone')})
    )
    subject = forms.CharField(
        max_length=200,
        label=_('Sujet'),
        widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': _('Sujet de votre message')})
    )
    message = forms.CharField(
        label=_('Message'),
        widget=forms.Textarea(attrs={'class': 'form-control', 'rows': 5, 'placeholder': _('Votre message')})
    )

class NewsletterForm(forms.ModelForm):
    class Meta:
        model = NewsletterSubscription
        fields = ['email', 'name']
        widgets = {
            'email': forms.EmailInput(attrs={'class': 'form-control', 'placeholder': _('Votre email')}),
            'name': forms.TextInput(attrs={'class': 'form-control', 'placeholder': _('Votre nom (optionnel)')})
        }
