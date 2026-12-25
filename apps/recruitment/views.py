from django.core.exceptions import ValidationError
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods

from .models import JobOffer
from .services import respond


@never_cache
@require_http_methods(['GET', 'POST'])
def offer(request, token):
    """Candidate-facing page, protected by an unguessable link only."""
    job_offer = get_object_or_404(
        JobOffer.objects.select_related('position__department', 'candidacy__application'), token=token)
    if job_offer.status not in ('sent', 'accepted', 'rejected'):
        raise Http404
    error = ''
    if request.method == 'POST':
        if request.POST.get('answer') not in ('accept', 'decline'):
            error = 'Choisissez une réponse.'
        else:
            try:
                respond(job_offer, request.POST['answer'] == 'accept', request.POST.get('note', ''))
                return redirect('recruitment:offer', token=token)
            except ValidationError as exc:
                error = ' '.join(exc.messages)
    response = render(request, 'website/careers/offer.html', {'offer': job_offer, 'error': error}, )
    response['Referrer-Policy'] = 'no-referrer'
    response['X-Robots-Tag'] = 'noindex'
    return response
