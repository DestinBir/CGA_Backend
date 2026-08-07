from django import forms

from .models import Proforma, ProformaItem


class ProformaForm(forms.ModelForm):
    class Meta:
        model = Proforma
        fields = ['customer', 'date', 'valid_until', 'status', 'discount', 'notes']
        widgets = {
            'customer': forms.Select(attrs={'class': 'form-select'}),
            'date': forms.DateInput(attrs={'type': 'date', 'class': 'form-control'}),
            'valid_until': forms.DateInput(attrs={'type': 'date', 'class': 'form-control'}),
            'status': forms.Select(attrs={'class': 'form-select'}),
            'discount': forms.NumberInput(attrs={'class': 'form-control', 'step': '0.01'}),
            'notes': forms.Textarea(attrs={'rows': 3, 'class': 'form-control'}),
        }


class ProformaItemForm(forms.ModelForm):
    class Meta:
        model = ProformaItem
        fields = ['description', 'quantity', 'unit_price']
        widgets = {
            'description': forms.TextInput(attrs={'class': 'form-control'}),
            'quantity': forms.NumberInput(attrs={'class': 'form-control', 'step': '0.01'}),
            'unit_price': forms.NumberInput(attrs={'class': 'form-control', 'step': '0.01'}),
        }


ProformaItemFormSet = forms.inlineformset_factory(
    Proforma,
    ProformaItem,
    form=ProformaItemForm,
    extra=3,
    can_delete=True,
)
