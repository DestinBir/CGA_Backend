from datetime import date, timedelta

from django import forms
from django.utils import timezone

PRESETS = [('month', 'Ce mois'), ('last_month', 'Mois dernier'), ('quarter', 'Ce trimestre'), ('year', 'Cette année'),
           ('12m', '12 derniers mois'), ('custom', 'Personnalisée')]


def month_end(day):
    return (day.replace(day=28) + timedelta(days=4)).replace(day=1) - timedelta(days=1)


def bounds(preset, today=None):
    today = today or timezone.localdate()
    first = today.replace(day=1)
    if preset == 'month':
        return first, month_end(today)
    if preset == 'last_month':
        end = first - timedelta(days=1)
        return end.replace(day=1), end
    if preset == 'quarter':
        start = date(today.year, 3 * ((today.month - 1) // 3) + 1, 1)
        return start, month_end(start.replace(month=start.month + 2))
    if preset == '12m':
        return date(today.year - (today.month != 12), today.month % 12 + 1, 1), month_end(today)
    return date(today.year, 1, 1), date(today.year, 12, 31)


class PeriodForm(forms.Form):
    period = forms.ChoiceField(label='Période', choices=PRESETS, required=False)
    start = forms.DateField(label='Du', required=False, widget=forms.DateInput(attrs={'type': 'date'}, format='%Y-%m-%d'))
    end = forms.DateField(label='Au', required=False, widget=forms.DateInput(attrs={'type': 'date'}, format='%Y-%m-%d'))

    def clean(self):
        data = super().clean()
        if data.get('start') and data.get('end') and data['end'] < data['start']:
            raise forms.ValidationError('La date de fin précède la date de début.')
        return data


def resolve(params, default='year', extra=None):
    """(start, end, form). Invalid input falls back to the default period."""
    values = params.copy()
    preset = values.get('period') or ('custom' if values.get('start') and values.get('end') else default)
    values['period'] = preset
    form = PeriodForm(values)
    for name, form_field in (extra or {}).items():
        form.fields[name] = form_field
    for form_field in form.fields.values():
        form_field.widget.attrs.setdefault('class', 'form-control')
    valid = form.is_valid()
    data = form.cleaned_data if hasattr(form, 'cleaned_data') else {}
    if valid and preset == 'custom' and data.get('start') and data.get('end'):
        start, end = data['start'], data['end']
    else:
        start, end = bounds(preset if preset != 'custom' else default)
        values['start'], values['end'] = start.isoformat(), end.isoformat()
    return start, end, form
