from django import forms


class ApplicationForm(forms.Form):
    full_name = forms.CharField(label='Nom complet', max_length=200)
    email = forms.EmailField(label='E-mail')
    phone = forms.CharField(label='Téléphone', max_length=50)
    organization = forms.CharField(label='Organisation ou école', max_length=200, required=False)
    motivation = forms.CharField(label='Votre motivation', max_length=2000, required=False, widget=forms.Textarea(attrs={'rows': 4}))
    website = forms.CharField(required=False, widget=forms.HiddenInput)       # bots fill it

    def clean_website(self):
        if self.cleaned_data['website']:
            raise forms.ValidationError('Envoi refusé.')
        return ''
