import json

from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_POST, require_safe

from apps.core.utils.ratelimit import rate_limit

from . import webpush
from .models import Category, NotificationPreference, PushDevice
from .services import register_device
from .tasks import send_push

HELP = {
    Category.APPROVAL: 'Demandes qui attendent votre décision.',
    Category.DEADLINE: 'Relances, contrats et documents à échéance.',
    Category.RECRUITMENT: 'Candidatures, entretiens et offres.',
    Category.PROJECT: 'Tâches, commentaires et livraisons.',
    Category.FINANCE: 'Factures, paiements et budgets.',
    Category.HR: 'Congés, contrats et évaluations.',
    Category.MESSAGE: 'Nouveaux messages de vos collègues.',
    Category.ANNOUNCEMENT: 'Messages de l’entreprise.',
    Category.GENERAL: 'Tout le reste.',
}


@login_required
def preferences(request):
    saved = {p.category: p for p in NotificationPreference.objects.filter(user=request.user)}
    if request.method == 'POST':
        for category in Category.values:
            NotificationPreference.objects.update_or_create(
                user=request.user,
                category=category,
                defaults={
                    'in_app': f'{category}-in_app' in request.POST,
                    'email': f'{category}-email' in request.POST,
                    'push': f'{category}-push' in request.POST,
                },
            )
        messages.success(request, 'Préférences enregistrées.')
        return redirect('erp:notification_preferences')
    rows = [
        {
            'value': value,
            'label': label,
            'help': HELP[value],
            'in_app': saved[value].in_app if value in saved else True,
            'email': saved[value].email if value in saved else False,
            'push': saved[value].push if value in saved else True,
            'push_only': value == Category.MESSAGE,
        }
        for value, label in Category.choices
    ]
    return render(
        request,
        'erp/preferences.html',
        {'page_title': 'Préférences de notification', 'rows': rows, 'devices': request.user.push_devices.all()},
    )


@require_safe
@never_cache
def service_worker(request):
    """Served from the root, or the browser would limit it to /static/."""
    return HttpResponse(
        (settings.BASE_DIR / 'static/js/sw.js').read_bytes(), content_type='text/javascript; charset=utf-8'
    )


def _device_name(agent):
    browser = next(
        (
            name
            for mark, name in (
                ('Edg', 'Edge'),
                ('OPR', 'Opera'),
                ('SamsungBrowser', 'Samsung Internet'),
                ('Firefox', 'Firefox'),
                ('Chrome', 'Chrome'),
                ('Safari', 'Safari'),
            )
            if mark in agent
        ),
        'Navigateur',
    )
    system = next(
        (
            name
            for mark, name in (
                ('iPhone', 'iPhone'),
                ('iPad', 'iPad'),
                ('Android', 'Android'),
                ('Windows', 'Windows'),
                ('Mac OS', 'Mac'),
                ('Linux', 'Linux'),
            )
            if mark in agent
        ),
        '',
    )
    return f'{browser} · {system}' if system else browser


def _body(request):
    try:
        data = json.loads(request.body)
    except ValueError:
        return {}
    return data if isinstance(data, dict) else {}


@login_required
@require_POST
@rate_limit('push-device', max_requests=30, period=60)
def push_save(request):
    data = _body(request)
    keys = data.get('keys') if isinstance(data.get('keys'), dict) else {}
    values = [data.get('endpoint'), keys.get('p256dh'), keys.get('auth')]
    if (
        not webpush.enabled()
        or not all(isinstance(v, str) for v in values)
        or not webpush.valid_endpoint(values[0])
        or not webpush.valid_keys(*values[1:])
    ):
        return JsonResponse({'error': 'Cet appareil ne peut pas être enregistré.'}, status=400)
    device = register_device(request.user, *values, _device_name(request.META.get('HTTP_USER_AGENT', '')))
    request.session['push_device'] = device.pk  # signing out forgets the device
    return JsonResponse({'device': device.pk})


@login_required
@require_POST
def push_forget(request):
    """The full address is known only to the browser that owns it: no other proof is needed."""
    endpoint = _body(request).get('endpoint')
    if isinstance(endpoint, str):
        PushDevice.objects.filter(digest=PushDevice.digest_of(endpoint)).delete()
    request.session.pop('push_device', None)
    return JsonResponse({})


@login_required
@require_POST
@rate_limit('push-test', max_requests=5, period=60)
def push_test(request):
    device = get_object_or_404(PushDevice, pk=request.session.get('push_device'), user=request.user)
    # Sent now rather than queued, so that the person sees whether it really left.
    result = send_push.apply(
        args=[
            device.pk,
            {
                'title': 'CGA Enterprise',
                'body': 'Les notifications fonctionnent sur cet appareil.',
                'url': '/dashboard/notifications/',
            },
        ]
    ).result
    if result == 'sent':
        return JsonResponse({})
    return JsonResponse(
        {
            'error': 'Cet appareil n’est plus abonné. Désactivez puis réactivez les notifications.'
            if result == 'gone'
            else 'Le service de notification du navigateur est injoignable. Réessayez plus tard.'
        },
        status=502,
    )


@login_required
@require_POST
def push_remove(request, pk):
    get_object_or_404(PushDevice, pk=pk, user=request.user).delete()
    messages.success(request, 'Appareil retiré.')
    return redirect('erp:notification_preferences')
