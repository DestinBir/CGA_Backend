"""Audiences, consent and delivery protection around ``website.Newsletter``."""
from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models

from apps.access.models import AppendOnlyModel
from apps.organization.models import Stamped

USER = settings.AUTH_USER_MODEL


class Audience(Stamped):
    name = models.CharField('Nom', max_length=150, unique=True)
    description = models.CharField('Description', max_length=255, blank=True)
    members = models.ManyToManyField('website.NewsletterSubscription', blank=True, related_name='audiences', verbose_name='Abonnés choisis')
    sources = models.JSONField('Origines incluses', default=list, blank=True)
    subscribed_after = models.DateField('Abonnés depuis le', null=True, blank=True)

    class Meta:
        ordering = ['name']
        verbose_name = 'Groupe de diffusion'
        verbose_name_plural = 'Groupes de diffusion'

    def __str__(self):
        return self.name

    def subscribers(self):
        """Chosen people plus everyone matching the criteria; never someone who left."""
        from apps.website.models import NewsletterSubscription
        wanted = models.Q(pk__in=self.members.values('pk'))
        if self.sources or self.subscribed_after:
            rule = models.Q(source__in=self.sources) if self.sources else models.Q()
            if self.subscribed_after:
                rule &= models.Q(subscribed_at__date__gte=self.subscribed_after)
            wanted |= rule
        return NewsletterSubscription.objects.filter(wanted, status='active')

    @property
    def size(self):
        return self.subscribers().count()


class MessageTemplate(Stamped):
    name = models.CharField('Nom', max_length=150, unique=True)
    subject = models.CharField('Objet', max_length=300)
    content_html = models.TextField('Contenu (HTML)')

    class Meta:
        ordering = ['name']
        verbose_name = 'Modèle de message'
        verbose_name_plural = 'Modèles de message'

    def __str__(self):
        return self.name


class CampaignTarget(Stamped):
    """Which audiences a campaign reaches. No target means every active subscriber."""
    newsletter = models.OneToOneField('website.Newsletter', on_delete=models.CASCADE, related_name='target', verbose_name='Campagne')
    audiences = models.ManyToManyField(Audience, related_name='campaigns', verbose_name='Groupes')

    class Meta:
        verbose_name = 'Ciblage'
        verbose_name_plural = 'Ciblages'

    def __str__(self):
        return f'Ciblage de {self.newsletter.title}'


class Suppression(Stamped):
    REASONS = [('bounce', 'Adresse en erreur'), ('complaint', 'Signalé comme indésirable'), ('manual', 'Demande de la personne')]
    email = models.EmailField('E-mail', unique=True)
    reason = models.CharField('Motif', max_length=20, choices=REASONS)
    detail = models.CharField('Détail', max_length=255, blank=True)

    class Meta:
        ordering = ['-created_at']
        verbose_name = 'Adresse exclue'
        verbose_name_plural = 'Adresses exclues'

    def __str__(self):
        return self.email

    def clean(self):
        self.email = (self.email or '').strip().lower()
        if not self.email:
            raise ValidationError({'email': 'Adresse obligatoire.'})


class ConsentRecord(AppendOnlyModel):
    email = models.EmailField('E-mail', db_index=True)
    status = models.CharField('Consentement', max_length=20)
    source = models.CharField('Origine', max_length=30, blank=True)
    ip_address = models.GenericIPAddressField('Adresse IP', null=True, blank=True)
    created_at = models.DateTimeField('Date', auto_now_add=True)

    class Meta:
        ordering = ['-created_at', '-pk']
        verbose_name = 'Consentement'
        verbose_name_plural = 'Registre des consentements'

    def __str__(self):
        return f'{self.email} : {self.status}'
