import hashlib
import secrets

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.utils import timezone

from apps.organization.models import Stamped

USER = settings.AUTH_USER_MODEL
SCOPES = [
    ('products:read', 'Lire les produits et versions'),
    ('customers:read', 'Lire les abonnés'), ('customers:write', 'Créer et modifier les abonnés'),
    ('subscriptions:read', 'Lire les abonnements et factures'), ('usage:write', 'Déclarer la consommation'),
    ('leads:write', 'Envoyer des prospects'), ('projects:read', 'Lire les projets'),
    ('certificates:read', 'Vérifier des certificats'), ('bounces:write', 'Signaler des e-mails en erreur'),
]
EVENTS = [
    ('subscription.activated', 'Abonnement activé'), ('subscription.renewed', 'Abonnement renouvelé'),
    ('subscription.suspended', 'Abonnement suspendu'), ('subscription.cancelled', 'Abonnement résilié'),
    ('invoice.issued', 'Facture émise'), ('invoice.paid', 'Facture payée'),
    ('release.published', 'Version publiée'), ('lead.created', 'Prospect créé'), ('ping', 'Test'),
]


def _choices(values, allowed, name):
    unknown = set(values or []) - {key for key, _ in allowed}
    if unknown:
        raise ValidationError({name: f'Valeur inconnue : {", ".join(sorted(unknown))}'})


class ApiClient(Stamped):
    name = models.CharField('Nom', max_length=150, unique=True)
    product = models.ForeignKey('products.Product', on_delete=models.CASCADE, null=True, blank=True, related_name='api_clients',
                                verbose_name='Produit',
                                help_text='Un client rattaché à un produit ne voit que les données de ce produit.')
    owner = models.ForeignKey(USER, on_delete=models.SET_NULL, null=True, blank=True, related_name='api_clients',
                              verbose_name='Responsable')
    scopes = models.JSONField('Droits', default=list, blank=True)
    rate_limit = models.PositiveIntegerField('Requêtes par minute', default=60,
                                             validators=[MinValueValidator(1), MaxValueValidator(6000)])
    is_active = models.BooleanField('Actif', default=True)
    notes = models.TextField('Notes', blank=True)

    class Meta:
        ordering = ['name']
        verbose_name = 'Client API'
        verbose_name_plural = 'Clients API'

    def __str__(self):
        return self.name

    is_authenticated = True     # DRF treats the client as the caller

    def clean(self):
        _choices(self.scopes, SCOPES, 'scopes')

    @property
    def scopes_label(self):
        return ', '.join(self.scopes) or 'aucun'


class ApiKey(models.Model):
    client = models.ForeignKey(ApiClient, on_delete=models.CASCADE, related_name='keys', verbose_name='Client')
    label = models.CharField('Libellé', max_length=100)
    prefix = models.CharField('Début de la clé', max_length=12, unique=True, editable=False)
    key_hash = models.CharField(max_length=64, editable=False)
    expires_at = models.DateTimeField('Expire le', null=True, blank=True)
    revoked_at = models.DateTimeField('Révoquée le', null=True, blank=True, editable=False)
    last_used_at = models.DateTimeField('Dernier usage', null=True, blank=True, editable=False)
    created_at = models.DateTimeField('Créée le', auto_now_add=True)
    created_by = models.ForeignKey(USER, on_delete=models.SET_NULL, null=True, editable=False, related_name='+',
                                   verbose_name='Créée par')

    class Meta:
        ordering = ['-created_at']
        verbose_name = 'Clé API'
        verbose_name_plural = 'Clés API'

    def __str__(self):
        return f'{self.label} ({self.prefix}…)'

    @staticmethod
    def digest(raw):
        # A 256-bit random key cannot be guessed offline, so a fast hash is enough.
        return hashlib.sha256(raw.encode()).hexdigest()

    @classmethod
    def issue(cls, client, label, user, expires_at=None):
        raw = f'cga_{secrets.token_urlsafe(32)}'
        key = cls.objects.create(client=client, label=label, prefix=raw[:12], key_hash=cls.digest(raw), created_by=user,
                                 expires_at=expires_at)
        return key, raw

    @property
    def status(self):
        if self.revoked_at:
            return 'Révoquée'
        if self.expires_at and self.expires_at <= timezone.now():
            return 'Expirée'
        return 'Active'


class ApiRequestLog(models.Model):
    """Metadata only: bodies, query strings and headers are never stored."""

    client = models.ForeignKey(ApiClient, on_delete=models.SET_NULL, null=True, blank=True, related_name='requests', verbose_name='Client')
    method = models.CharField('Méthode', max_length=8)
    path = models.CharField('Chemin', max_length=255)
    status = models.PositiveSmallIntegerField('Réponse', db_index=True)
    error = models.CharField('Erreur', max_length=255, blank=True)
    duration_ms = models.PositiveIntegerField('Durée (ms)')
    ip_address = models.GenericIPAddressField('Adresse IP', null=True, blank=True)
    created_at = models.DateTimeField('Date', auto_now_add=True, db_index=True)

    class Meta:
        ordering = ['-created_at', '-pk']
        verbose_name = 'Requête API'
        verbose_name_plural = 'Journal des requêtes'

    def __str__(self):
        return f'{self.method} {self.path} → {self.status}'


class WebhookEndpoint(Stamped):
    name = models.CharField('Nom', max_length=150)
    product = models.ForeignKey('products.Product', on_delete=models.CASCADE, null=True, blank=True, related_name='webhooks',
                                verbose_name='Produit', help_text='Vide : événements de tous les produits.')
    url = models.URLField('Adresse', help_text='HTTPS obligatoire.')
    events = models.JSONField('Événements', default=list)
    encrypted_secret = models.BinaryField(editable=False, default=bytes)
    is_active = models.BooleanField('Actif', default=True)

    class Meta:
        ordering = ['name']
        verbose_name = 'Webhook'
        verbose_name_plural = 'Webhooks'

    def __str__(self):
        return self.name

    def clean(self):
        _choices(self.events, EVENTS, 'events')
        if self.url and not self.url.startswith('https://'):
            raise ValidationError({'url': 'Utilisez une adresse HTTPS.'})

    @property
    def events_label(self):
        return ', '.join(self.events)


class WebhookDelivery(models.Model):
    STATUS = [('pending', 'En attente'), ('delivered', 'Livrée'), ('retrying', 'Nouvel essai prévu'), ('failed', 'Échec')]
    endpoint = models.ForeignKey(WebhookEndpoint, on_delete=models.CASCADE, related_name='deliveries', verbose_name='Webhook')
    event = models.CharField('Événement', max_length=60)
    payload = models.JSONField('Contenu', default=dict)
    status = models.CharField('Statut', max_length=20, choices=STATUS, default='pending')
    attempts = models.PositiveSmallIntegerField('Essais', default=0)
    response_status = models.PositiveSmallIntegerField('Réponse', null=True, blank=True)
    error = models.CharField('Erreur', max_length=255, blank=True)
    next_attempt_at = models.DateTimeField('Prochain essai', null=True, blank=True)
    delivered_at = models.DateTimeField('Livrée le', null=True, blank=True)
    created_at = models.DateTimeField('Créée le', auto_now_add=True)

    class Meta:
        ordering = ['-created_at', '-pk']
        verbose_name = 'Livraison'
        verbose_name_plural = 'Historique des livraisons'
        indexes = [models.Index(fields=['status', 'next_attempt_at'], name='api_delivery_due_idx')]

    def __str__(self):
        return f'{self.event} → {self.endpoint}'


class Integration(Stamped):
    HEALTH = [('unknown', 'Inconnu'), ('healthy', 'Opérationnel'), ('degraded', 'Dégradé'), ('down', 'Hors service')]
    name = models.CharField('Service', max_length=150, unique=True)
    purpose = models.CharField('Usage', max_length=255)
    health_url = models.URLField('Adresse de vérification', blank=True)
    credential_variable = models.CharField(
        "Variable d'environnement", max_length=100, blank=True,
        help_text="Nom de la variable qui contient l'accès. La valeur ne s'inscrit jamais ici.")
    health = models.CharField('État', max_length=20, choices=HEALTH, default='unknown', editable=False)
    health_detail = models.CharField('Détail', max_length=255, blank=True, editable=False)
    checked_at = models.DateTimeField('Vérifié le', null=True, blank=True, editable=False)
    is_active = models.BooleanField('Surveillé', default=True)

    class Meta:
        ordering = ['name']
        verbose_name = 'Intégration'
        verbose_name_plural = 'Intégrations'

    def __str__(self):
        return self.name

    @property
    def credential_state(self):
        import os
        if not self.credential_variable:
            return 'Non requis'
        return 'Configuré' if os.getenv(self.credential_variable) else 'Manquant'
