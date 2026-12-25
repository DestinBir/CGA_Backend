from django.contrib import messages
from django.shortcuts import get_object_or_404, redirect, render

from apps.core.utils.ratelimit import rate_limit

from . import services
from .forms import ApplicationForm
from .models import Program


def program_list(request):
    programs = [(p, [c for c in p.cohorts.all() if c.is_open]) for p in Program.objects.filter(is_public=True).prefetch_related('cohorts', 'courses')]
    return render(request, 'website/training/list.html', {'programs': programs})


@rate_limit('training-application', max_requests=5, period=600)
def program_detail(request, slug):
    program = get_object_or_404(Program, slug=slug, is_public=True)
    cohorts = [c for c in program.cohorts.order_by('start_date') if c.is_open]
    form = ApplicationForm(request.POST if request.method == 'POST' else None)
    cohort = next((c for c in cohorts if str(c.pk) == request.POST.get('cohort')), None)
    if request.method == 'POST' and form.is_valid():
        if cohort is None:
            form.add_error(None, 'Choisissez une session ouverte.')
        else:
            data = {k: v for k, v in form.cleaned_data.items() if k != 'website'}
            services.apply(cohort, **data)
            # Same answer whether or not the address was already known.
            messages.success(request, 'Votre demande est enregistrée. Nous vous écrirons pour la confirmer.')
            return redirect('training:program', slug=slug)
    return render(request, 'website/training/detail.html', {
        'program': program, 'cohorts': cohorts, 'form': form, 'objectives': [l for l in program.objectives.splitlines() if l.strip()]})


@rate_limit('certificate-check', max_requests=20, period=300)
def verify(request, number=''):
    number = request.POST.get('number', number).strip()
    if request.method == 'POST' and number and '/' not in number:
        return redirect('training:verify_number', number=number.upper())
    response = render(request, 'website/training/verify.html', {'number': number, 'result': services.lookup(number) if number else None})
    response['X-Robots-Tag'] = 'noindex'
    return response
