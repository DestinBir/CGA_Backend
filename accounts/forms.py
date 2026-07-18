from django import forms
from django.contrib.auth.forms import AuthenticationForm, UserChangeForm, SetPasswordForm
from django.core.validators import RegexValidator
from .models import User, PasswordResetCode

class LoginForm(AuthenticationForm):
    username = forms.CharField(
        widget=forms.TextInput(attrs={
            'class': 'form-control',
            'placeholder': 'Nom d\'utilisateur ou Email'
        })
    )
    password = forms.CharField(
        widget=forms.PasswordInput(attrs={
            'class': 'form-control',
            'placeholder': 'Mot de passe'
        })
    )

class ProfileEditForm(forms.ModelForm):
    class Meta:
        model = User
        fields = ['first_name', 'last_name', 'email', 'phone', 'avatar']
        widgets = {
            'first_name': forms.TextInput(attrs={'class': 'form-control'}),
            'last_name': forms.TextInput(attrs={'class': 'form-control'}),
            'email': forms.EmailInput(attrs={'class': 'form-control'}),
            'phone': forms.TextInput(attrs={'class': 'form-control'}),
            'avatar': forms.FileInput(attrs={'class': 'form-control'}),
        }


code_validator = RegexValidator(
    regex=r'^CGA-[A-Z0-9]{6}$',
    message='Le code doit être au format CGA-XXXXXX (6 caractères alphanumériques majuscules après CGA-)'
)

class ForgotPasswordForm(forms.Form):
    email = forms.EmailField(
        widget=forms.EmailInput(attrs={
            'class': 'form-control',
            'placeholder': 'votre@email.com',
            'autofocus': True,
        }),
        label='Adresse email'
    )

class ResetPasswordForm(forms.Form):
    code = forms.CharField(
        widget=forms.TextInput(attrs={
            'class': 'form-control',
            'placeholder': 'CGA-XXXXXX',
            'autofocus': True,
        }),
        label='Code de vérification',
        validators=[code_validator],
    )
    new_password1 = forms.CharField(
        widget=forms.PasswordInput(attrs={
            'class': 'form-control',
            'placeholder': 'Nouveau mot de passe',
        }),
        label='Nouveau mot de passe',
    )
    new_password2 = forms.CharField(
        widget=forms.PasswordInput(attrs={
            'class': 'form-control',
            'placeholder': 'Confirmer le mot de passe',
        }),
        label='Confirmer le mot de passe',
    )

    def __init__(self, *args, **kwargs):
        self.user = kwargs.pop('user', None)
        super().__init__(*args, **kwargs)

    def clean_code(self):
        code = self.cleaned_data['code']
        try:
            reset_code = PasswordResetCode.objects.get(code=code, is_used=False)
            if not reset_code.is_valid:
                raise forms.ValidationError('Ce code a expiré. Veuillez en demander un nouveau.')
        except PasswordResetCode.DoesNotExist:
            raise forms.ValidationError('Code invalide.')
        return code

    def clean_new_password2(self):
        password1 = self.cleaned_data.get('new_password1')
        password2 = self.cleaned_data.get('new_password2')
        if password1 and password2 and password1 != password2:
            raise forms.ValidationError('Les mots de passe ne correspondent pas.')
        if password1 and len(password1) < 8:
            raise forms.ValidationError('Le mot de passe doit contenir au moins 8 caractères.')
        return password2
