from django import forms

from apps.erp.resource import Action, Child, Resource, register, register_module

from . import services
from .models import EVENTS, SCOPES, ApiClient, ApiKey, ApiRequestLog, Integration, WebhookDelivery, WebhookEndpoint

register_module('api_management', 'API et intégrations', 'fa-plug', 60, links=[
    ('Documentation API', 'api:docs', 'fa-book', 'api_management.view_client')])


def multiple(choices):
    return forms.MultipleChoiceField(choices=choices, required=False, widget=forms.CheckboxSelectMultiple)


class ClientForm(forms.ModelForm):
    scopes = multiple(SCOPES)
    scopes.label = 'Droits'

    class Meta:
        model = ApiClient
        fields = ('name', 'product', 'owner', 'rate_limit', 'is_active', 'scopes', 'notes')


class EndpointForm(forms.ModelForm):
    events = multiple(EVENTS)
    events.label = 'Événements'

    class Meta:
        model = WebhookEndpoint
        fields = ('name', 'product', 'url', 'is_active', 'events')


class Base(Resource):
    module = 'api_management'
    sensitive_module = True


@register
class ClientResource(Base):
    model, slug, noun, icon = ApiClient, 'clients', 'client', 'fa-key'
    form_class = ClientForm
    list_display = ('name', 'product', 'owner', ('Droits', 'scopes_label'), 'rate_limit', 'is_active')
    list_filter = ('product', 'is_active')
    search_fields = ('name',)
    select_related = ('product', 'owner')
    detail_fields = ('name', 'product', 'owner', ('Droits', 'scopes_label'), 'rate_limit', 'is_active', 'notes')
    children = (Child(('api_management', 'keys'), 'client'), Child(('api_management', 'requests'), 'client'))
    actions = (Action('new-key', 'Créer une clé', services.create_key, 'manage', lambda c: c.is_active,
                      fields=lambda c: {'label': forms.CharField(label='Libellé', max_length=100),
                                        'expires_at': forms.DateTimeField(label='Expire le', required=False)}, style='primary', icon='fa-key'),
               Action('deactivate', 'Désactiver', services.deactivate_client, 'manage', lambda c: c.is_active, style='danger', icon='fa-ban',
                      confirm='Les applications qui utilisent ses clés cesseront aussitôt de fonctionner.'))


@register
class KeyResource(Base):
    model, slug, noun, icon = ApiKey, 'keys', 'client', 'fa-key'
    list_display = ('label', 'client', 'prefix', ('Statut', 'status'), 'expires_at', 'last_used_at', 'created_by')
    select_related = ('client', 'created_by')
    search_fields = ('label', 'prefix', 'client__name')
    detail_fields = list_display + ('created_at', 'revoked_at')
    can_create = can_update = can_delete = False
    actions = (Action('revoke', 'Révoquer', services.revoke_key, 'manage', lambda k: not k.revoked_at, style='danger', icon='fa-ban',
                      confirm='Une clé révoquée ne peut pas être rétablie.'),)


@register
class RequestResource(Base):
    model, slug, noun, icon = ApiRequestLog, 'requests', 'request', 'fa-list'
    list_display = ('created_at', 'client', 'method', 'path', 'status', 'duration_ms', 'error', 'ip_address')
    list_filter = ('client',)
    search_fields = ('path', 'method', 'error')
    select_related = ('client',)
    date_field = 'created_at'
    detail_fields = list_display
    can_create = can_update = can_delete = False


@register
class EndpointResource(Base):
    model, slug, noun, icon = WebhookEndpoint, 'webhooks', 'webhook', 'fa-satellite-dish'
    form_class = EndpointForm
    list_display = ('name', 'product', 'url', ('Événements', 'events_label'), 'is_active')
    list_filter = ('product', 'is_active')
    search_fields = ('name', 'url')
    select_related = ('product',)
    detail_fields = ('name', 'product', 'url', 'is_active', ('Événements', 'events_label'),
                     ('Secret de signature', lambda w: 'Configuré' if w.encrypted_secret else 'À générer'))
    children = (Child(('api_management', 'deliveries'), 'endpoint'),)
    actions = (Action('secret', 'Générer le secret', services.new_secret, 'manage', style='primary', icon='fa-shield-halved',
                      confirm="Le secret précédent cessera d'être utilisé."),
               Action('ping', 'Envoyer un test', services.ping, 'manage', lambda w: w.is_active and bool(w.encrypted_secret), icon='fa-paper-plane'))


@register
class DeliveryResource(Base):
    model, slug, noun, icon = WebhookDelivery, 'deliveries', 'webhook', 'fa-truck-fast'
    list_display = ('created_at', 'endpoint', 'event', 'status', 'attempts', 'response_status', 'error', 'next_attempt_at')
    list_filter = ('status', 'endpoint')
    select_related = ('endpoint',)
    date_field = 'created_at'
    detail_fields = list_display + ('payload',)
    can_create = can_update = can_delete = False
    actions = (Action('retry', 'Réessayer', services.retry, 'manage', lambda d: d.status in ('failed', 'retrying'), icon='fa-rotate'),)


@register
class IntegrationResource(Base):
    model, slug, noun, icon = Integration, 'integrations', 'integration', 'fa-plug-circle-check'
    list_display = ('name', 'purpose', 'health', 'health_detail', ('Accès', 'credential_state'), 'checked_at')
    list_filter = ('health', 'is_active')
    search_fields = ('name', 'purpose')
    fields = ('name', 'purpose', 'health_url', 'credential_variable', 'is_active')
    detail_fields = fields + (('Accès', 'credential_state'), 'health', 'health_detail', 'checked_at')
    actions = (Action('check', "Vérifier l'état", services.check_integration, 'update', icon='fa-heart-pulse'),)
