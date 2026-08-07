from django import forms

from apps.core.models import Permission, Role

from .models import CompanySettings


class CompanySettingsForm(forms.ModelForm):
    class Meta:
        model = CompanySettings
        fields = [
            'company_name', 'slogan', 'logo', 'address', 'phone', 'email', 'website',
            'currency', 'currency_symbol', 'tva_rate', 'footer_text', 'legal_info',
            'quote_prefix', 'proforma_prefix', 'order_prefix', 'invoice_prefix',
            'payment_prefix', 'delivery_prefix',
        ]
        widgets = {
            'logo': forms.FileInput(attrs={'class': 'form-control'}),
            'legal_info': forms.Textarea(attrs={'rows': 4, 'class': 'form-control'}),
            'footer_text': forms.TextInput(attrs={'class': 'form-control'}),
        }


class RoleForm(forms.ModelForm):
    permissions = forms.ModelMultipleChoiceField(
        queryset=Permission.objects.all().order_by('module', 'action'),
        widget=forms.CheckboxSelectMultiple,
        required=False,
    )

    class Meta:
        model = Role
        fields = ['code', 'name', 'description', 'permissions']
        widgets = {
            'description': forms.Textarea(attrs={'rows': 3, 'class': 'form-control'}),
        }
