from django import forms

from .models import ProductionStep, STEP_TYPES


class ProductionStepForm(forms.ModelForm):
    class Meta:
        model = ProductionStep
        fields = ['step_type', 'status', 'operator', 'start_date', 'end_date', 'observations']
        widgets = {
            'step_type': forms.Select(attrs={'class': 'form-select'}),
            'status': forms.Select(attrs={'class': 'form-select'}),
            'operator': forms.Select(attrs={'class': 'form-select'}),
            'start_date': forms.DateTimeInput(attrs={'type': 'datetime-local', 'class': 'form-control'}),
            'end_date': forms.DateTimeInput(attrs={'type': 'datetime-local', 'class': 'form-control'}),
            'observations': forms.Textarea(attrs={'rows': 3, 'class': 'form-control'}),
        }
