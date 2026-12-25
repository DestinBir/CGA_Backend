"""Startup portfolio management: incubation programs, founders, KPIs,
funding, milestones and mentoring.

This app only adds new tables. It links to existing data (users, clients)
with nullable SET_NULL keys, so it never blocks or alters existing records.
"""
from decimal import Decimal

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.urls import reverse
from django.utils import timezone
from django.utils.text import slugify

from apps.core.utils.validators import validate_image_size

MONEY = dict(max_digits=14, decimal_places=2)


class Cohort(models.Model):
    """An incubation or acceleration program (batch of startups)."""

    PROGRAM_TYPES = [
        ('pre_incubation', 'Pré-incubation'),
        ('incubation', 'Incubation'),
        ('acceleration', 'Accélération'),
        ('venture_studio', 'Venture studio (startup interne)'),
    ]

    name = models.CharField('Nom du programme', max_length=150)
    program_type = models.CharField('Type', max_length=30, choices=PROGRAM_TYPES, default='incubation')
    start_date = models.DateField('Début')
    end_date = models.DateField('Fin', null=True, blank=True)
    description = models.TextField('Description', blank=True)
    is_active = models.BooleanField('Programme en cours', default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = 'Programme / cohorte'
        verbose_name_plural = 'Programmes / cohortes'
        ordering = ['-start_date']

    def __str__(self):
        return self.name

    def clean(self):
        if self.end_date and self.start_date and self.end_date < self.start_date:
            raise ValidationError({'end_date': 'La fin doit être postérieure au début.'})


class Startup(models.Model):
    STAGE_CHOICES = [
        ('idea', 'Idée'),
        ('mvp', 'MVP / prototype'),
        ('early_traction', 'Premiers clients'),
        ('growth', 'Croissance'),
        ('scale', 'Passage à l\'échelle'),
    ]
    STATUS_CHOICES = [
        ('applicant', 'Candidate'),
        ('incubating', 'En incubation'),
        ('accelerating', 'En accélération'),
        ('alumni', 'Alumni'),
        ('paused', 'En pause'),
        ('closed', 'Fermée'),
    ]
    RELATIONSHIP_CHOICES = [
        ('incubated', 'Incubée / accompagnée'),
        ('owned', 'Startup interne (filiale)'),
        ('invested', 'Participation / investissement'),
        ('partner', 'Partenaire'),
    ]
    HEALTH_CHOICES = [
        ('on_track', 'Sur la bonne voie'),
        ('at_risk', 'À risque'),
        ('critical', 'Critique'),
    ]
    ACTIVE_STATUSES = ('incubating', 'accelerating')

    name = models.CharField('Nom', max_length=150)
    slug = models.SlugField(unique=True, blank=True, max_length=170)
    logo = models.ImageField('Logo', upload_to='startups/logos/', blank=True, null=True,
                             validators=[validate_image_size])
    tagline = models.CharField('Accroche', max_length=200, blank=True)
    description = models.TextField('Description / problème résolu', blank=True)
    sector = models.CharField('Secteur', max_length=100, blank=True,
                              help_text='Ex. Fintech, Agritech, Santé, Éducation')
    business_model = models.CharField('Modèle économique', max_length=150, blank=True)

    relationship = models.CharField('Relation avec CGA', max_length=20,
                                    choices=RELATIONSHIP_CHOICES, default='incubated')
    stage = models.CharField('Stade', max_length=20, choices=STAGE_CHOICES, default='idea')
    status = models.CharField('Statut', max_length=20, choices=STATUS_CHOICES, default='applicant')
    health = models.CharField('Santé', max_length=20, choices=HEALTH_CHOICES, default='on_track')
    cohort = models.ForeignKey(Cohort, on_delete=models.SET_NULL, null=True, blank=True,
                               related_name='startups', verbose_name='Programme')

    founded_date = models.DateField('Date de création', null=True, blank=True)
    joined_date = models.DateField('Entrée dans le programme', null=True, blank=True)
    exit_date = models.DateField('Sortie du programme', null=True, blank=True)
    country = models.CharField('Pays', max_length=100, default='RD Congo', blank=True)
    city = models.CharField('Ville', max_length=100, default='Bukavu', blank=True)
    website = models.URLField('Site web', blank=True)
    email = models.EmailField('Email de contact', blank=True)
    phone = models.CharField('Téléphone', max_length=30, blank=True)
    team_size = models.PositiveIntegerField('Taille de l\'équipe', default=1)

    # CGA's own stake
    equity_percent = models.DecimalField('Participation CGA (%)', max_digits=5, decimal_places=2,
                                         default=0, validators=[MinValueValidator(0), MaxValueValidator(100)])
    cga_investment = models.DecimalField('Montant investi par CGA', default=0,
                                         validators=[MinValueValidator(0)], **MONEY)
    currency = models.CharField('Devise', max_length=3, default='USD')

    manager = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
                                related_name='managed_startups', verbose_name='Chargé de suivi')
    client = models.ForeignKey('clients.Client', on_delete=models.SET_NULL, null=True, blank=True,
                               related_name='startups', verbose_name='Fiche client liée',
                               help_text='Pour facturer des services à cette startup.')
    notes = models.TextField('Notes internes', blank=True)

    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True,
                                   blank=True, related_name='created_startups')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'Startup'
        verbose_name_plural = 'Startups'
        ordering = ['name']
        indexes = [models.Index(fields=['status']), models.Index(fields=['stage'])]

    def __str__(self):
        return self.name

    def get_absolute_url(self):
        return reverse('startups:detail', kwargs={'pk': self.pk})

    def save(self, *args, **kwargs):
        if not self.slug:
            base = slugify(self.name)[:150] or 'startup'
            slug, counter = base, 1
            while Startup.objects.filter(slug=slug).exclude(pk=self.pk).exists():
                counter += 1
                slug = f'{base}-{counter}'
            self.slug = slug
        super().save(*args, **kwargs)

    def clean(self):
        if self.exit_date and self.joined_date and self.exit_date < self.joined_date:
            raise ValidationError({'exit_date': 'La sortie doit être postérieure à l\'entrée.'})

    @property
    def is_active(self):
        return self.status in self.ACTIVE_STATUSES

    @property
    def latest_kpi(self):
        return self.kpis.order_by('-period').first()

    @property
    def total_raised(self):
        return self.funding_rounds.filter(status='closed').aggregate(
            total=models.Sum('amount'))['total'] or Decimal('0')

    @property
    def milestone_progress(self):
        total = self.milestones.count()
        if not total:
            return 0
        return round(self.milestones.filter(status='done').count() * 100 / total)

    @property
    def stake_value(self):
        """Value of CGA's stake based on the last post-money valuation."""
        last = self.funding_rounds.filter(status='closed', post_money_valuation__gt=0).order_by('-date').first()
        if not last:
            return None
        return (last.post_money_valuation * self.equity_percent / 100).quantize(Decimal('0.01'))


class Founder(models.Model):
    startup = models.ForeignKey(Startup, on_delete=models.CASCADE, related_name='founders')
    full_name = models.CharField('Nom complet', max_length=150)
    role = models.CharField('Rôle', max_length=100, blank=True, help_text='Ex. CEO, CTO')
    email = models.EmailField('Email', blank=True)
    phone = models.CharField('Téléphone', max_length=30, blank=True)
    linkedin = models.URLField('LinkedIn', blank=True)
    equity_percent = models.DecimalField('Parts (%)', max_digits=5, decimal_places=2, null=True, blank=True,
                                         validators=[MinValueValidator(0), MaxValueValidator(100)])
    is_primary = models.BooleanField('Contact principal', default=False)

    class Meta:
        verbose_name = 'Fondateur'
        verbose_name_plural = 'Fondateurs'
        ordering = ['-is_primary', 'full_name']

    def __str__(self):
        return f'{self.full_name} ({self.startup})'


class StartupKPI(models.Model):
    """Monthly reporting submitted by (or collected from) the startup."""

    startup = models.ForeignKey(Startup, on_delete=models.CASCADE, related_name='kpis')
    period = models.DateField('Mois', help_text='Choisissez n\'importe quel jour du mois concerné.')
    revenue = models.DecimalField('Chiffre d\'affaires', default=0, validators=[MinValueValidator(0)], **MONEY)
    expenses = models.DecimalField('Dépenses', default=0, validators=[MinValueValidator(0)], **MONEY)
    cash_balance = models.DecimalField('Trésorerie fin de mois', default=0, **MONEY)
    customers = models.PositiveIntegerField('Clients payants', default=0)
    active_users = models.PositiveIntegerField('Utilisateurs actifs', default=0)
    headcount = models.PositiveIntegerField('Effectif', default=0)
    notes = models.TextField('Commentaire', blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = 'Indicateur mensuel'
        verbose_name_plural = 'Indicateurs mensuels'
        ordering = ['-period']
        constraints = [
            models.UniqueConstraint(fields=['startup', 'period'], name='unique_startup_kpi_period'),
        ]

    def __str__(self):
        return f'{self.startup} — {self.period:%m/%Y}'

    def save(self, *args, **kwargs):
        if self.period:
            self.period = self.period.replace(day=1)  # one entry per month
        super().save(*args, **kwargs)

    def validate_unique(self, exclude=None):
        if self.period:
            self.period = self.period.replace(day=1)
        super().validate_unique(exclude=exclude)

    @property
    def net_burn(self):
        """Monthly cash consumed (0 when profitable)."""
        return max(self.expenses - self.revenue, Decimal('0'))

    @property
    def runway_months(self):
        """Months of cash left at the current burn; None when not burning."""
        if self.net_burn <= 0:
            return None
        return (max(self.cash_balance, Decimal('0')) / self.net_burn).quantize(Decimal('0.1'))


class FundingRound(models.Model):
    ROUND_TYPES = [
        ('grant', 'Subvention / prix'),
        ('pre_seed', 'Pre-seed'),
        ('seed', 'Seed'),
        ('series_a', 'Série A'),
        ('loan', 'Prêt'),
        ('cga', 'Investissement CGA'),
        ('other', 'Autre'),
    ]
    STATUS_CHOICES = [
        ('planned', 'Prévu'),
        ('in_progress', 'En négociation'),
        ('closed', 'Conclu'),
        ('cancelled', 'Abandonné'),
    ]

    startup = models.ForeignKey(Startup, on_delete=models.CASCADE, related_name='funding_rounds')
    round_type = models.CharField('Type', max_length=20, choices=ROUND_TYPES, default='seed')
    investor = models.CharField('Investisseur / bailleur', max_length=200, blank=True)
    amount = models.DecimalField('Montant', validators=[MinValueValidator(0)], **MONEY)
    currency = models.CharField('Devise', max_length=3, default='USD')
    post_money_valuation = models.DecimalField('Valorisation post-money', default=0,
                                               validators=[MinValueValidator(0)], **MONEY)
    date = models.DateField('Date', default=timezone.now)
    status = models.CharField('Statut', max_length=20, choices=STATUS_CHOICES, default='planned')
    notes = models.TextField('Notes', blank=True)

    class Meta:
        verbose_name = 'Levée de fonds'
        verbose_name_plural = 'Levées de fonds'
        ordering = ['-date']

    def __str__(self):
        return f'{self.get_round_type_display()} — {self.startup}'


class StartupMilestone(models.Model):
    STATUS_CHOICES = [
        ('todo', 'À faire'),
        ('in_progress', 'En cours'),
        ('done', 'Atteint'),
        ('missed', 'Manqué'),
    ]

    startup = models.ForeignKey(Startup, on_delete=models.CASCADE, related_name='milestones')
    title = models.CharField('Objectif', max_length=200)
    description = models.TextField('Détails', blank=True)
    due_date = models.DateField('Échéance', null=True, blank=True)
    status = models.CharField('Statut', max_length=20, choices=STATUS_CHOICES, default='todo')
    completed_date = models.DateField('Atteint le', null=True, blank=True)

    class Meta:
        verbose_name = 'Jalon'
        verbose_name_plural = 'Jalons'
        ordering = ['status', 'due_date']

    def __str__(self):
        return self.title

    def save(self, *args, **kwargs):
        if self.status == 'done' and not self.completed_date:
            self.completed_date = timezone.localdate()
        elif self.status != 'done':
            self.completed_date = None
        super().save(*args, **kwargs)

    @property
    def is_overdue(self):
        return bool(self.due_date and self.status in ('todo', 'in_progress')
                    and self.due_date < timezone.localdate())


class MentoringSession(models.Model):
    startup = models.ForeignKey(Startup, on_delete=models.CASCADE, related_name='sessions')
    mentor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
                               related_name='startup_sessions', verbose_name='Mentor (interne)')
    external_mentor = models.CharField('Mentor externe', max_length=150, blank=True)
    date = models.DateField('Date', default=timezone.now)
    duration_minutes = models.PositiveIntegerField('Durée (minutes)', default=60)
    topic = models.CharField('Sujet', max_length=200)
    notes = models.TextField('Compte rendu', blank=True)
    action_items = models.TextField('Actions à mener', blank=True)
    next_session = models.DateField('Prochaine séance', null=True, blank=True)

    class Meta:
        verbose_name = 'Séance de mentorat'
        verbose_name_plural = 'Séances de mentorat'
        ordering = ['-date']

    def __str__(self):
        return f'{self.topic} — {self.startup}'

    @property
    def mentor_name(self):
        if self.mentor:
            return self.mentor.get_full_name() or self.mentor.username
        return self.external_mentor or '—'
