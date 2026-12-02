from django.apps import apps
from django.core import signing
from django.core.exceptions import FieldDoesNotExist
from django.db import models
from django.http import JsonResponse
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_POST

from .suggestions import SECRET_NAME, TOKEN_SALT, allowed_queryset


@never_cache
@require_POST
def field_suggestions(request):
    if not request.user.is_authenticated:
        return JsonResponse({'error': 'Authentification requise.'}, status=401)
    try:
        payload = signing.loads(request.POST.get('token', ''), salt=TOKEN_SALT, max_age=3600)
        if not isinstance(payload, dict) or payload.get('user') != request.user.pk:
            raise signing.BadSignature
        model_label = payload['model']
        field_name = payload['field']
        if not isinstance(model_label, str) or not isinstance(field_name, str) or SECRET_NAME.search(field_name):
            raise signing.BadSignature
        queryset = allowed_queryset(request.user, model_label)
        if queryset is None:
            return JsonResponse({'error': 'Accès interdit.'}, status=403)
        model = apps.get_model(model_label)
        field = model._meta.get_field(field_name)
        if not isinstance(field, (models.CharField, models.TextField)) or field.choices:
            raise signing.BadSignature
    except (signing.BadSignature, KeyError, LookupError, FieldDoesNotExist, ValueError):
        return JsonResponse({'error': 'Demande de suggestion invalide.'}, status=400)
    query = request.POST.get('q', '').strip()
    if len(query) < 2:
        return JsonResponse({'suggestions': []})
    if len(query) > 200:
        return JsonResponse({'error': 'Recherche trop longue.'}, status=400)
    values = queryset.filter(**{f'{field_name}__icontains': query}).exclude(
        **{field_name: ''}
    ).order_by(field_name).values_list(field_name, flat=True).distinct()[:10]
    return JsonResponse({'suggestions': list(values)})
