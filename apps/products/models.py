from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Q
from django.utils import timezone

from apps.organization.models import Stamped

USER = settings.AUTH_USER_MODEL


class Product(Stamped):
    LIFECYCLE = [('idea', 'Idée'), ('research', 'Recherche'), ('development', 'Développement'), ('testing', 'Test'),
                 ('production', 'Production'), ('maintenance', 'Maintenance'), ('discontinued', 'Arrêté')]
    ENTITY = [('cga', 'Code, Growth Alive (CGA)'), ('separate', 'Entité juridique distincte')]
    name = models.CharField('Nom', max_length=150, unique=True)
    slug = models.SlugField('Identifiant', max_length=80, unique=True)
    tagline = models.CharField('Accroche', max_length=200, blank=True)
    description = models.TextField('Description', blank=True)
    logo = models.ImageField('Logo', upload_to='products/logos/', blank=True)
    lifecycle = models.CharField('Étape', max_length=20, choices=LIFECYCLE, default='idea')
    legal_entity = models.CharField(
        'Porté par', max_length=10, choices=ENTITY, default='cga',
        help_text="Les revenus d'une entité distincte n'entrent jamais dans la comptabilité de CGA.")
    entity_name = models.CharField("Nom de l'entité distincte", max_length=200, blank=True)
    startup = models.ForeignKey('startups.Startup', on_delete=models.SET_NULL, null=True, blank=True,
                                related_name='products', verbose_name='Startup liée')
    owner = models.ForeignKey(USER, on_delete=models.SET_NULL, null=True, blank=True, related_name='owned_products',
                              verbose_name='Responsable produit')
    tech_lead = models.ForeignKey(USER, on_delete=models.SET_NULL, null=True, blank=True, related_name='led_products',
                                  verbose_name='Responsable technique')
    project = models.ForeignKey('projects.Project', on_delete=models.SET_NULL, null=True, blank=True,
                                related_name='products', verbose_name='Projet de développement')
    website = models.URLField('Site web', blank=True)
    repository_url = models.URLField('Dépôt de code', blank=True)
    launched_on = models.DateField('Lancé le', null=True, blank=True)
    is_public = models.BooleanField('Présenté sur le site public', default=False)

    class Meta:
        ordering = ['name']
        verbose_name = 'Produit'
        verbose_name_plural = 'Produits'

    def __str__(self):
        return self.name

    @property
    def in_cga_books(self):
        return self.legal_entity == 'cga'

    @property
    def current_version(self):
        return self.releases.filter(status='released').first()

    @property
    def entity_label(self):
        return self.entity_name if self.legal_entity == 'separate' else 'CGA'

    def clean(self):
        if self.legal_entity == 'separate' and not self.entity_name:
            raise ValidationError({'entity_name': "Nommez l'entité juridique qui porte ce produit."})


class Release(Stamped):
    STATUS = [('planned', 'Planifiée'), ('testing', 'En test'), ('released', 'Publiée'), ('withdrawn', 'Retirée')]
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name='releases', verbose_name='Produit')
    version = models.CharField('Version', max_length=50)
    title = models.CharField('Titre', max_length=200, blank=True)
    notes = models.TextField('Notes de version', blank=True)
    status = models.CharField('Statut', max_length=20, choices=STATUS, default='planned', editable=False)
    planned_for = models.DateField('Prévue le', null=True, blank=True)
    released_at = models.DateTimeField('Publiée le', null=True, blank=True, editable=False)
    released_by = models.ForeignKey(USER, on_delete=models.SET_NULL, null=True, blank=True, editable=False,
                                    related_name='+', verbose_name='Publiée par')

    class Meta:
        ordering = ['-released_at', '-pk']
        verbose_name = 'Version'
        verbose_name_plural = 'Versions'
        constraints = [models.UniqueConstraint(fields=['product', 'version'], name='prod_unique_version',
                                               violation_error_message='Cette version existe déjà.')]

    def __str__(self):
        return f'{self.product} {self.version}'


class Environment(Stamped):
    KINDS = [('development', 'Développement'), ('staging', 'Préproduction'), ('production', 'Production')]
    HEALTH = [('unknown', 'Inconnu'), ('healthy', 'Opérationnel'), ('degraded', 'Dégradé'), ('down', 'Hors service')]
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name='environments', verbose_name='Produit')
    kind = models.CharField('Type', max_length=20, choices=KINDS)
    url = models.URLField('Adresse', blank=True)
    hosting = models.CharField('Hébergement', max_length=200, blank=True)
    release = models.ForeignKey(Release, on_delete=models.SET_NULL, null=True, blank=True, related_name='environments',
                                verbose_name='Version déployée')
    health = models.CharField('État', max_length=20, choices=HEALTH, default='unknown', editable=False)
    checked_at = models.DateTimeField('Vérifié le', null=True, blank=True, editable=False)
    notes = models.TextField('Notes', blank=True, help_text="N'inscrivez jamais de mot de passe ni de clé ici.")

    class Meta:
        ordering = ['product', 'kind']
        verbose_name = 'Environnement'
        verbose_name_plural = 'Environnements'
        constraints = [models.UniqueConstraint(fields=['product', 'kind'], name='prod_unique_environment',
                                               violation_error_message='Cet environnement existe déjà.')]

    def __str__(self):
        return f'{self.product} — {self.get_kind_display()}'

    def clean(self):
        if self.release_id and self.product_id and self.release.product_id != self.product_id:
            raise ValidationError({'release': "Cette version est celle d'un autre produit."})


class Maintenance(Stamped):
    KINDS = [('corrective', 'Correction'), ('preventive', 'Préventive'), ('security', 'Sécurité'), ('incident', 'Incident')]
    STATUS = [('scheduled', 'Planifiée'), ('in_progress', 'En cours'), ('completed', 'Terminée'), ('cancelled', 'Annulée')]
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name='maintenances', verbose_name='Produit')
    environment = models.ForeignKey(Environment, on_delete=models.SET_NULL, null=True, blank=True,
                                    related_name='maintenances', verbose_name='Environnement')
    kind = models.CharField('Type', max_length=20, choices=KINDS)
    title = models.CharField('Objet', max_length=200)
    description = models.TextField('Description', blank=True)
    status = models.CharField('Statut', max_length=20, choices=STATUS, default='scheduled')
    starts_at = models.DateTimeField('Début', default=timezone.now)
    ends_at = models.DateTimeField('Fin', null=True, blank=True)
    responsible = models.ForeignKey(USER, on_delete=models.SET_NULL, null=True, blank=True, related_name='maintenances',
                                    verbose_name='Responsable')

    class Meta:
        ordering = ['-starts_at']
        verbose_name = 'Maintenance'
        verbose_name_plural = 'Maintenances'
        constraints = [models.CheckConstraint(condition=Q(ends_at__isnull=True) | Q(ends_at__gte=models.F('starts_at')),
                                              name='prod_maintenance_dates', violation_error_message='La fin doit suivre le début.')]

    def __str__(self):
        return self.title

    @property
    def downtime_hours(self):
        return round((self.ends_at - self.starts_at).total_seconds() / 3600, 1) if self.ends_at else None
