import hashlib
import hmac
import json
import logging
import secrets
import time
from datetime import timedelta

import urllib3
from django.db import transaction
from django.db.models import Q
from django.shortcuts import render
from django.utils import timezone

from apps.access.context import current_actor
from apps.core.utils.crypto import decrypt_secret, encrypt_secret

from . import http
from .models import ApiKey, ApiRequestLog, Integration, WebhookDelivery, WebhookEndpoint

logger = logging.getLogger(__name__)
RETRY_MINUTES = (1, 5, 30, 120, 720)
LOG_RETENTION_DAYS = 90


def _show_once(title, label, value, back):
    response = render(None, 'erp/api/secret.html', {'title': title, 'label': label, 'value': value, 'back': back})
    response['Cache-Control'] = 'no-store'
    response['Referrer-Policy'] = 'no-referrer'
    return response


# ---------------------------------------------------------------- keys

def create_key(client, user, label, expires_at=None):
    from apps.erp.resource import get_resource
    key, raw = ApiKey.issue(client, label, user, expires_at)
    return _show_once(f'Clé « {key.label} » pour {client}', 'Clé API', raw,
                      get_resource('api_management', 'clients').url('detail', client.pk))


def revoke_key(key, user):
    key.revoked_at = timezone.now()
    key.save()
    return 'Clé révoquée : elle est refusée dès maintenant.'


def deactivate_client(client, user):
    client.is_active = False
    client.save()
    return 'Client désactivé, toutes ses clés sont refusées.'


# ---------------------------------------------------------------- webhooks

def new_secret(endpoint, user):
    from apps.erp.resource import get_resource
    raw = f'whsec_{secrets.token_urlsafe(32)}'
    endpoint.encrypted_secret = encrypt_secret(raw)
    endpoint.save()
    return _show_once(f'Secret de signature de « {endpoint} »', 'Secret', raw,
                      get_resource('api_management', 'webhooks').url('detail', endpoint.pk))


def sign(secret, timestamp, body):
    return hmac.new(secret.encode(), f'{timestamp}.'.encode() + body, hashlib.sha256).hexdigest()


def emit(event, data, product=None):
    """Queue an event for every interested endpoint, once the change is committed."""
    endpoints = WebhookEndpoint.objects.filter(is_active=True).filter(Q(product=None) | Q(product=product))
    for endpoint in endpoints:
        if event in endpoint.events:
            _queue(WebhookDelivery.objects.create(endpoint=endpoint, event=event, payload=data))


def _queue(delivery):
    from .tasks import deliver_webhook

    def send():
        try:
            deliver_webhook.delay(delivery.pk)
        except Exception:       # broker down: the periodic task picks it up
            logger.exception('Webhook delivery %s could not be queued', delivery.pk)
    transaction.on_commit(send)


def deliver(pk):
    with transaction.atomic():      # claim it, so two workers never send it together
        delivery = WebhookDelivery.objects.select_for_update().select_related('endpoint').get(pk=pk)
        now = timezone.now()
        if delivery.status in ('delivered', 'failed') or (delivery.next_attempt_at and delivery.next_attempt_at > now):
            return delivery.status
        delivery.attempts += 1
        delivery.next_attempt_at = now + timedelta(minutes=2)
        delivery.save()
    endpoint = delivery.endpoint
    body = json.dumps({'id': delivery.pk, 'event': delivery.event, 'created_at': delivery.created_at.isoformat(),
                       'data': delivery.payload}, separators=(',', ':')).encode()
    stamp = str(int(time.time()))
    delivery.response_status, delivery.error = None, ''
    if not endpoint.is_active:
        delivery.error = 'Webhook désactivé.'
    elif not endpoint.encrypted_secret:
        delivery.error = 'Générez d’abord le secret de signature.'
    else:
        signature = sign(decrypt_secret(bytes(endpoint.encrypted_secret)), stamp, body)
        try:
            delivery.response_status, _ = http.request('POST', endpoint.url, body=body, headers={
                'Content-Type': 'application/json', 'X-CGA-Event': delivery.event, 'X-CGA-Delivery': str(delivery.pk),
                'X-CGA-Signature': f't={stamp},v1={signature}'})
        except http.UnsafeAddress as error:
            delivery.error = str(error)
        except urllib3.exceptions.HTTPError as error:
            delivery.error = type(error).__name__
    if delivery.response_status and 200 <= delivery.response_status < 300:
        delivery.status, delivery.delivered_at, delivery.next_attempt_at = 'delivered', timezone.now(), None
    elif delivery.attempts > len(RETRY_MINUTES):
        delivery.status, delivery.next_attempt_at = 'failed', None
    else:
        delivery.status = 'retrying'
        delivery.next_attempt_at = timezone.now() + timedelta(minutes=RETRY_MINUTES[delivery.attempts - 1])
    delivery.save()
    return delivery.status


def deliver_due():
    due = WebhookDelivery.objects.filter(status__in=('pending', 'retrying')).filter(
        Q(next_attempt_at=None) | Q(next_attempt_at__lte=timezone.now())).values_list('pk', flat=True)[:200]
    return [deliver(pk) for pk in list(due)]


def ping(endpoint, user):
    delivery = WebhookDelivery.objects.create(endpoint=endpoint, event='ping', payload={'message': 'Test CGA Enterprise'})
    _queue(delivery)
    return 'Test envoyé : consultez l’historique des livraisons.'


def retry(delivery, user):
    delivery.status, delivery.next_attempt_at, delivery.attempts = 'pending', None, 0
    delivery.save()
    _queue(delivery)
    return 'Nouvel essai lancé.'


# ---------------------------------------------------------------- monitoring

def check_integration(integration, user=None):
    if integration.credential_state == 'Manquant':
        integration.health, integration.health_detail = 'down', f'Variable {integration.credential_variable} absente.'
    elif integration.health_url:
        integration.health, integration.health_detail = http.probe(integration.health_url)
    else:
        integration.health, integration.health_detail = 'unknown', 'Aucune adresse à vérifier.'
    integration.checked_at = timezone.now()
    integration.save()
    return f'{integration.get_health_display()} : {integration.health_detail}'


def check_all():
    from apps.products.models import Environment
    from apps.products.services import check_environment
    changed = 0
    for item in Integration.objects.filter(is_active=True):
        check_integration(item)
        changed += 1
    for environment in Environment.objects.filter(kind='production').exclude(url=''):
        check_environment(environment)
        changed += 1
    return changed


def purge_logs():
    return ApiRequestLog.objects.filter(created_at__lt=timezone.now() - timedelta(days=LOG_RETENTION_DAYS)).delete()[0]
