from django import forms
from django.contrib.auth import get_user_model

from .models import Cohort, Founder, FundingRound, MentoringSession, Startup, StartupKPI, StartupMilestone

DATE_WIDGET = forms.DateInput(format='%Y-%m-%d', attrs={'type': 'date', 'class': 'form-control'})


class StyledModelForm(forms.ModelForm):
    """Apply the dashboard's form-control styling and HTML date inputs."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            widget = field.widget
            if isinstance(widget, forms.DateInput):
                field.widget = DATE_WIDGET
            elif isinstance(widget, forms.Textarea):
                widget.attrs.setdefault('rows', 3)
            if not isinstance(field.widget, (forms.CheckboxInput, forms.ClearableFileInput)):
                field.widget.attrs.setdefault('class', 'form-control')


def staff_users():
    return get_user_model().objects.filter(is_active=True).exclude(role='internship').order_by('first_name', 'username')


class StartupForm(StyledModelForm):
    class Meta:
        model = Startup
        fields = [
            'name', 'tagline', 'logo', 'sector', 'business_model', 'relationship', 'status', 'stage',
            'health', 'cohort', 'manager', 'joined_date', 'exit_date', 'founded_date', 'team_size',
            'equity_percent', 'cga_investment', 'currency', 'client', 'email', 'phone', 'website',
            'city', 'country', 'description', 'notes',
        ]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['manager'].queryset = staff_users()


class CohortForm(StyledModelForm):
    class Meta:
        model = Cohort
        fields = ['name', 'program_type', 'start_date', 'end_date', 'is_active', 'description']


class FounderForm(StyledModelForm):
    class Meta:
        model = Founder
        fields = ['full_name', 'role', 'email', 'phone', 'linkedin', 'equity_percent', 'is_primary']


class StartupKPIForm(StyledModelForm):
    class Meta:
        model = StartupKPI
        fields = ['period', 'revenue', 'expenses', 'cash_balance', 'customers', 'active_users',
                  'headcount', 'notes']

    def clean_period(self):
        period = self.cleaned_data['period'].replace(day=1)
        # `startup` is not a form field, so Django skips the unique check: do it here.
        duplicates = StartupKPI.objects.filter(startup_id=self.instance.startup_id, period=period)
        if self.instance.pk:
            duplicates = duplicates.exclude(pk=self.instance.pk)
        if self.instance.startup_id and duplicates.exists():
            raise forms.ValidationError('Les indicateurs de ce mois existent déjà : modifiez-les.')
        return period


class FundingRoundForm(StyledModelForm):
    class Meta:
        model = FundingRound
        fields = ['round_type', 'status', 'investor', 'amount', 'currency', 'post_money_valuation',
                  'date', 'notes']


class StartupMilestoneForm(StyledModelForm):
    class Meta:
        model = StartupMilestone
        fields = ['title', 'status', 'due_date', 'description']


class MentoringSessionForm(StyledModelForm):
    class Meta:
        model = MentoringSession
        fields = ['date', 'topic', 'mentor', 'external_mentor', 'duration_minutes', 'notes',
                  'action_items', 'next_session']

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['mentor'].queryset = staff_users()

    def clean(self):
        data = super().clean()
        if not data.get('mentor') and not data.get('external_mentor'):
            raise forms.ValidationError('Indiquez un mentor interne ou externe.')
        return data
