"""Commercial relations around the existing ``clients.Client``."""
from decimal import Decimal

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import FileExtensionValidator, MaxValueValidator, MinValueValidator
from django.db import models
from django.utils import timezone

from apps.organization.models import Stamped
from apps.core.utils.validators import validate_document_size, validate_file_signature

USER = settings.AUTH_USER_MODEL
CURRENCIES = [('USD', 'USD'), ('CDF', 'CDF')]
MONEY = dict(max_digits=14, decimal_places=2, validators=[MinValueValidator(Decimal('0'))])
FILES = [FileExtensionValidator(['pdf', 'doc', 'docx', 'odt']), validate_document_size, validate_file_signature]


def owner(name, label='Responsable'):
    return models.ForeignKey(USER, on_delete=models.SET_NULL, null=True, blank=True, related_name=name, verbose_name=label)


class Organization(Stamped):
    name = models.CharField('Nom', max_length=200, unique=True)
    industry = models.CharField('Secteur', max_length=100, blank=True)
    website = models.URLField('Site web', blank=True)
    city = models.CharField('Ville', max_length=100, blank=True)
    country = models.CharField('Pays', max_length=100, default='RDC')
    client = models.OneToOneField('clients.Client', on_delete=models.SET_NULL, null=True, blank=True, related_name='organization',
                                  verbose_name='Fiche client')
    owner = owner('crm_organizations')
    notes = models.TextField('Notes', blank=True)

    class Meta:
        ordering = ['name']
        verbose_name = 'Organisation'
        verbose_name_plural = 'Organisations'

    def __str__(self):
        return self.name


class ContactPerson(Stamped):
    organization = models.ForeignKey(Organization, on_delete=models.CASCADE, null=True, blank=True, related_name='contacts',
                                     verbose_name='Organisation')
    client = models.ForeignKey('clients.Client', on_delete=models.CASCADE, null=True, blank=True, related_name='contacts',
                               verbose_name='Client')
    full_name = models.CharField('Nom complet', max_length=200)
    role = models.CharField('Fonction', max_length=150, blank=True)
    email = models.EmailField('E-mail', blank=True)
    phone = models.CharField('Téléphone', max_length=50, blank=True)
    is_primary = models.BooleanField('Contact principal', default=False)

    class Meta:
        ordering = ['full_name']
        verbose_name = 'Contact'
        verbose_name_plural = 'Contacts'

    def __str__(self):
        return self.full_name

    def clean(self):
        if not self.organization_id and not self.client_id:
            raise ValidationError('Rattachez ce contact à une organisation ou à un client.')


class Lead(Stamped):
    SOURCES = [('website', 'Formulaire du site'), ('quote', 'Demande de devis'), ('api', 'API'), ('referral', 'Recommandation'),
               ('event', 'Événement'), ('social', 'Réseaux sociaux'), ('direct', 'Contact direct')]
    STATUS = [('new', 'Nouveau'), ('contacted', 'Contacté'), ('qualified', 'Qualifié'), ('converted', 'Converti'), ('lost', 'Perdu')]
    name = models.CharField('Nom', max_length=200)
    company = models.CharField('Entreprise', max_length=200, blank=True)
    email = models.EmailField('E-mail', blank=True)
    phone = models.CharField('Téléphone', max_length=50, blank=True)
    interest = models.CharField('Besoin', max_length=300, blank=True)
    message = models.TextField('Message', blank=True)
    source = models.CharField('Origine', max_length=20, choices=SOURCES, default='direct')
    status = models.CharField('Statut', max_length=20, choices=STATUS, default='new')
    owner = owner('crm_leads')
    product = models.ForeignKey('products.Product', on_delete=models.SET_NULL, null=True, blank=True, related_name='leads',
                                verbose_name='Produit')
    contact_request = models.OneToOneField('website.Contact', on_delete=models.SET_NULL, null=True, blank=True, editable=False,
                                           related_name='lead', verbose_name='Message du site')
    quote_request = models.OneToOneField('website.Quote', on_delete=models.SET_NULL, null=True, blank=True, editable=False,
                                         related_name='lead', verbose_name='Demande de devis')
    lost_reason = models.CharField('Motif de perte', max_length=255, blank=True)

    class Meta:
        ordering = ['-created_at']
        verbose_name = 'Prospect'
        verbose_name_plural = 'Prospects'

    def __str__(self):
        return f'{self.name} ({self.company})' if self.company else self.name

    def clean(self):
        if not self.email and not self.phone:
            raise ValidationError('Indiquez un e-mail ou un téléphone.')
        if self.status == 'lost' and not self.lost_reason:
            raise ValidationError({'lost_reason': 'Indiquez pourquoi ce prospect est perdu.'})


class Opportunity(Stamped):
    STAGES = [('qualification', 'Qualification'), ('needs', 'Analyse du besoin'), ('proposal', 'Proposition'),
              ('negotiation', 'Négociation'), ('won', 'Gagnée'), ('lost', 'Perdue')]
    PROBABILITY = {'qualification': 10, 'needs': 25, 'proposal': 50, 'negotiation': 75, 'won': 100, 'lost': 0}
    title = models.CharField('Intitulé', max_length=200)
    client = models.ForeignKey('clients.Client', on_delete=models.PROTECT, null=True, blank=True, related_name='opportunities',
                               verbose_name='Client')
    organization = models.ForeignKey(Organization, on_delete=models.PROTECT, null=True, blank=True, related_name='opportunities',
                                     verbose_name='Organisation')
    lead = models.OneToOneField(Lead, on_delete=models.SET_NULL, null=True, blank=True, related_name='opportunity', verbose_name='Prospect')
    stage = models.CharField('Étape', max_length=20, choices=STAGES, default='qualification')
    amount = models.DecimalField('Montant estimé', default=0, **MONEY)
    currency = models.CharField('Devise', max_length=3, choices=CURRENCIES, default='USD')
    probability = models.PositiveSmallIntegerField('Probabilité (%)', null=True, blank=True, validators=[MaxValueValidator(100)],
                                                   help_text="Vide : probabilité habituelle de l'étape.")
    expected_close = models.DateField('Signature prévue', null=True, blank=True)
    closed_on = models.DateField('Conclue le', null=True, blank=True, editable=False)
    lost_reason = models.CharField('Motif de perte', max_length=255, blank=True)
    owner = owner('crm_opportunities')
    description = models.TextField('Description', blank=True)

    class Meta:
        ordering = ['stage', '-amount']
        verbose_name = 'Opportunité'
        verbose_name_plural = 'Opportunités'

    def __str__(self):
        return self.title

    @property
    def party(self):
        return self.client or self.organization or self.lead

    @property
    def chance(self):
        return self.PROBABILITY[self.stage] if self.probability is None or self.stage in ('won', 'lost') else self.probability

    @property
    def weighted(self):
        return (self.amount * self.chance / 100).quantize(Decimal('0.01'))

    def clean(self):
        if not (self.client_id or self.organization_id or self.lead_id):
            raise ValidationError('Rattachez cette opportunité à un client, une organisation ou un prospect.')
        if self.stage == 'lost' and not self.lost_reason:
            raise ValidationError({'lost_reason': 'Indiquez pourquoi cette opportunité est perdue.'})


class Interaction(Stamped):
    KINDS = [('call', 'Appel'), ('email', 'E-mail'), ('meeting', 'Réunion'), ('visit', 'Visite'), ('message', 'Message'), ('note', 'Note')]
    STATUS = [('planned', 'Prévu'), ('done', 'Effectué'), ('cancelled', 'Annulé')]
    kind = models.CharField('Type', max_length=20, choices=KINDS)
    status = models.CharField('Statut', max_length=20, choices=STATUS, default='done')
    subject = models.CharField('Objet', max_length=200)
    summary = models.TextField('Compte rendu', blank=True)
    occurred_at = models.DateTimeField('Date', default=timezone.now)
    location = models.CharField('Lieu ou lien', max_length=255, blank=True)
    client = models.ForeignKey('clients.Client', on_delete=models.CASCADE, null=True, blank=True, related_name='interactions', verbose_name='Client')
    organization = models.ForeignKey(Organization, on_delete=models.CASCADE, null=True, blank=True, related_name='interactions', verbose_name='Organisation')
    lead = models.ForeignKey(Lead, on_delete=models.CASCADE, null=True, blank=True, related_name='interactions', verbose_name='Prospect')
    opportunity = models.ForeignKey(Opportunity, on_delete=models.CASCADE, null=True, blank=True, related_name='interactions', verbose_name='Opportunité')

    class Meta:
        ordering = ['-occurred_at']
        verbose_name = 'Échange'
        verbose_name_plural = 'Réunions et échanges'

    def __str__(self):
        return self.subject

    def clean(self):
        if not (self.client_id or self.organization_id or self.lead_id or self.opportunity_id):
            raise ValidationError('Rattachez cet échange à un client, une organisation, un prospect ou une opportunité.')


class FollowUp(Stamped):
    STATUS = [('todo', 'À faire'), ('done', 'Fait'), ('cancelled', 'Annulé')]
    subject = models.CharField('Relance', max_length=200)
    due_date = models.DateField('Échéance')
    assignee = owner('crm_follow_ups')
    status = models.CharField('Statut', max_length=20, choices=STATUS, default='todo')
    client = models.ForeignKey('clients.Client', on_delete=models.CASCADE, null=True, blank=True, related_name='follow_ups', verbose_name='Client')
    lead = models.ForeignKey(Lead, on_delete=models.CASCADE, null=True, blank=True, related_name='follow_ups', verbose_name='Prospect')
    opportunity = models.ForeignKey(Opportunity, on_delete=models.CASCADE, null=True, blank=True, related_name='follow_ups', verbose_name='Opportunité')
    notes = models.TextField('Notes', blank=True)

    class Meta:
        ordering = ['due_date']
        verbose_name = 'Relance'
        verbose_name_plural = 'Relances'

    def __str__(self):
        return self.subject


class Proposal(Stamped):
    STATUS = [('draft', 'Brouillon'), ('sent', 'Envoyée'), ('accepted', 'Acceptée'), ('rejected', 'Refusée'), ('expired', 'Expirée')]
    opportunity = models.ForeignKey(Opportunity, on_delete=models.PROTECT, related_name='proposals', verbose_name='Opportunité')
    title = models.CharField('Titre', max_length=200)
    amount = models.DecimalField('Montant', **MONEY)
    currency = models.CharField('Devise', max_length=3, choices=CURRENCIES, default='USD')
    valid_until = models.DateField('Valable jusqu’au')
    document = models.FileField('Document', upload_to='crm/proposals/', blank=True, validators=FILES)
    proforma = models.ForeignKey('finance.Proforma', on_delete=models.SET_NULL, null=True, blank=True, related_name='proposals',
                                 verbose_name='Proforma')
    status = models.CharField('Statut', max_length=20, choices=STATUS, default='draft', editable=False)
    sent_on = models.DateField('Envoyée le', null=True, blank=True, editable=False)
    answered_on = models.DateField('Réponse le', null=True, blank=True, editable=False)

    class Meta:
        ordering = ['-created_at']
        verbose_name = 'Proposition'
        verbose_name_plural = 'Propositions'

    def __str__(self):
        return self.title


class Contract(Stamped):
    STATUS = [('draft', 'Brouillon'), ('active', 'En vigueur'), ('expired', 'Expiré'), ('terminated', 'Résilié')]
    client = models.ForeignKey('clients.Client', on_delete=models.PROTECT, related_name='contracts', verbose_name='Client')
    opportunity = models.ForeignKey(Opportunity, on_delete=models.SET_NULL, null=True, blank=True, related_name='contracts', verbose_name='Opportunité')
    project = models.ForeignKey('projects.Project', on_delete=models.SET_NULL, null=True, blank=True, related_name='contracts', verbose_name='Projet')
    reference = models.CharField('Référence', max_length=100, unique=True)
    title = models.CharField('Objet', max_length=200)
    value = models.DecimalField('Valeur', default=0, **MONEY)
    currency = models.CharField('Devise', max_length=3, choices=CURRENCIES, default='USD')
    signed_on = models.DateField('Signé le', null=True, blank=True)
    start_date = models.DateField('Début')
    end_date = models.DateField('Fin', null=True, blank=True)
    document = models.FileField('Contrat signé', upload_to='crm/contracts/', blank=True, validators=FILES)
    status = models.CharField('Statut', max_length=20, choices=STATUS, default='draft', editable=False)
    notes = models.TextField('Notes', blank=True)

    class Meta:
        ordering = ['-start_date']
        verbose_name = 'Contrat'
        verbose_name_plural = 'Contrats'

    def __str__(self):
        return f'{self.reference} — {self.title}'

    def clean(self):
        if self.end_date and self.start_date and self.end_date < self.start_date:
            raise ValidationError({'end_date': 'La fin doit suivre le début.'})


class Partnership(Stamped):
    KINDS = [('commercial', 'Commercial'), ('technical', 'Technique'), ('academic', 'Académique'), ('funding', 'Financement'), ('media', 'Média')]
    STATUS = [('discussion', 'En discussion'), ('active', 'Actif'), ('expired', 'Terminé')]
    organization = models.ForeignKey(Organization, on_delete=models.PROTECT, related_name='partnerships', verbose_name='Organisation')
    kind = models.CharField('Type', max_length=20, choices=KINDS)
    title = models.CharField('Objet', max_length=200)
    status = models.CharField('Statut', max_length=20, choices=STATUS, default='discussion')
    start_date = models.DateField('Début', null=True, blank=True)
    end_date = models.DateField('Fin', null=True, blank=True)
    owner = owner('crm_partnerships')
    document = models.FileField('Convention', upload_to='crm/partnerships/', blank=True, validators=FILES)
    description = models.TextField('Description', blank=True)

    class Meta:
        ordering = ['organization__name']
        verbose_name = 'Partenariat'
        verbose_name_plural = 'Partenariats'

    def __str__(self):
        return f'{self.organization} — {self.title}'
