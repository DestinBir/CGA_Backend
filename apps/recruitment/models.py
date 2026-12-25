import uuid
from decimal import Decimal

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.utils import timezone

from apps.access.models import AppendOnlyModel
from apps.hr.models import CURRENCIES, EmploymentContract
from apps.organization.models import Stamped

USER = settings.AUTH_USER_MODEL


class Stage(models.TextChoices):
    SUBMITTED = 'submitted', 'Reçue'
    REVIEW = 'review', "En cours d'examen"
    SHORTLISTED = 'shortlisted', 'Présélectionnée'
    INTERVIEW_SCHEDULED = 'interview_scheduled', 'Entretien planifié'
    INTERVIEWED = 'interviewed', 'Entretien réalisé'
    SELECTED = 'selected', 'Retenue'
    OFFER_SENT = 'offer_sent', 'Offre envoyée'
    ACCEPTED = 'accepted', 'Offre acceptée'
    REJECTED = 'rejected', 'Rejetée'
    WITHDRAWN = 'withdrawn', 'Retirée'


class JobCategory(Stamped):
    name = models.CharField('Nom', max_length=150, unique=True)
    description = models.TextField('Description', blank=True)
    listings = models.ManyToManyField('website.JobListing', blank=True, related_name='categories',
                                      verbose_name='Offres')

    class Meta:
        ordering = ['name']
        verbose_name = "Catégorie d'emploi"
        verbose_name_plural = "Catégories d'emploi"

    def __str__(self):
        return self.name


class Candidacy(Stamped):
    """Recruitment follow-up of an application received on the public site."""

    application = models.OneToOneField('website.JobApplication', on_delete=models.CASCADE, related_name='candidacy',
                                       verbose_name='Candidature')
    listing = models.ForeignKey('website.JobListing', on_delete=models.SET_NULL, null=True, blank=True,
                                related_name='candidacies', verbose_name='Offre')
    stage = models.CharField('Étape', max_length=25, choices=Stage.choices, default=Stage.SUBMITTED)
    recruiter = models.ForeignKey(USER, on_delete=models.SET_NULL, null=True, blank=True, related_name='candidacies',
                                  verbose_name='Recruteur')
    rating = models.PositiveSmallIntegerField('Note (1-5)', null=True, blank=True,
                                              validators=[MinValueValidator(1), MaxValueValidator(5)])
    rejection_reason = models.CharField('Motif interne du rejet', max_length=255, blank=True, editable=False)
    employee = models.OneToOneField('hr.Employee', on_delete=models.SET_NULL, null=True, blank=True, editable=False,
                                    related_name='candidacy', verbose_name='Employé créé')

    class Meta:
        ordering = ['-created_at']
        verbose_name = 'Candidat'
        verbose_name_plural = 'Candidats'
        indexes = [models.Index(fields=['stage', '-created_at'], name='rec_stage_created_idx')]

    def __str__(self):
        return self.application.full_name

    @property
    def is_open(self):
        return self.stage not in (Stage.ACCEPTED, Stage.REJECTED, Stage.WITHDRAWN)


class StageHistory(AppendOnlyModel):
    candidacy = models.ForeignKey(Candidacy, on_delete=models.CASCADE, related_name='stage_history',
                                  verbose_name='Candidat')
    from_stage = models.CharField('De', max_length=25, choices=Stage.choices, blank=True)
    to_stage = models.CharField('Vers', max_length=25, choices=Stage.choices)
    note = models.CharField('Note', max_length=255, blank=True)
    changed_by = models.ForeignKey(USER, on_delete=models.SET_NULL, null=True, related_name='+', verbose_name='Par')
    created_at = models.DateTimeField('Date', auto_now_add=True)

    class Meta:
        ordering = ['-created_at', '-pk']
        verbose_name = "Changement d'étape"
        verbose_name_plural = 'Parcours du candidat'

    def __str__(self):
        return f'{self.candidacy} → {self.get_to_stage_display()}'


class CandidateNote(Stamped):
    candidacy = models.ForeignKey(Candidacy, on_delete=models.CASCADE, related_name='internal_notes',
                                  verbose_name='Candidat')
    body = models.TextField('Note interne')

    class Meta:
        ordering = ['-created_at']
        verbose_name = 'Note interne'
        verbose_name_plural = 'Notes internes'

    def __str__(self):
        return self.body[:60]


class Interview(Stamped):
    MODES = [('onsite', 'Sur place'), ('video', 'Visioconférence'), ('phone', 'Téléphone')]
    STATUS = [('scheduled', 'Planifié'), ('completed', 'Réalisé'), ('cancelled', 'Annulé')]
    candidacy = models.ForeignKey(Candidacy, on_delete=models.CASCADE, related_name='interviews',
                                  verbose_name='Candidat')
    scheduled_at = models.DateTimeField('Date et heure')
    duration_minutes = models.PositiveIntegerField('Durée (minutes)', default=45)
    mode = models.CharField('Mode', max_length=10, choices=MODES, default='onsite')
    location = models.CharField('Lieu ou lien', max_length=300, blank=True)
    interviewers = models.ManyToManyField(USER, related_name='interviews', verbose_name='Évaluateurs')
    status = models.CharField('Statut', max_length=15, choices=STATUS, default='scheduled', editable=False)

    class Meta:
        ordering = ['-scheduled_at']
        verbose_name = 'Entretien'
        verbose_name_plural = 'Entretiens'

    def __str__(self):
        return f'{self.candidacy} — {timezone.localtime(self.scheduled_at):%d/%m/%Y %H:%M}'


SCORE = dict(validators=[MinValueValidator(1), MaxValueValidator(5)], default=3)


class InterviewEvaluation(Stamped):
    ADVICE = [('hire', 'Recruter'), ('hold', 'À discuter'), ('reject', 'Ne pas retenir')]
    interview = models.ForeignKey(Interview, on_delete=models.CASCADE, related_name='evaluations',
                                  verbose_name='Entretien')
    evaluator = models.ForeignKey(USER, on_delete=models.SET_NULL, null=True, editable=False,
                                  related_name='interview_evaluations', verbose_name='Évaluateur')
    technical = models.PositiveSmallIntegerField('Technique (1-5)', **SCORE)
    communication = models.PositiveSmallIntegerField('Communication (1-5)', **SCORE)
    motivation = models.PositiveSmallIntegerField('Motivation (1-5)', **SCORE)
    advice = models.CharField('Avis', max_length=10, choices=ADVICE, default='hold')
    comments = models.TextField('Commentaires', blank=True)

    class Meta:
        ordering = ['-created_at']
        verbose_name = "Évaluation d'entretien"
        verbose_name_plural = "Évaluations d'entretien"
        constraints = [models.UniqueConstraint(fields=['interview', 'evaluator'], name='rec_one_evaluation_each')]

    def __str__(self):
        return f'{self.interview.candidacy} — {self.get_advice_display()}'

    @property
    def average(self):
        return round((self.technical + self.communication + self.motivation) / 3, 2)


class JobOffer(Stamped):
    STATUS = [('draft', 'Brouillon'), ('pending', 'À approuver'), ('approved', 'Approuvée'), ('sent', 'Envoyée'),
              ('accepted', 'Acceptée'), ('rejected', 'Déclinée'), ('cancelled', 'Annulée')]
    candidacy = models.ForeignKey(Candidacy, on_delete=models.PROTECT, related_name='offers', verbose_name='Candidat')
    token = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    position = models.ForeignKey('organization.JobPosition', on_delete=models.PROTECT, related_name='offers',
                                 verbose_name='Poste')
    contract_type = models.CharField('Contrat', max_length=20, choices=EmploymentContract.TYPES, default='cdi')
    salary = models.DecimalField('Salaire mensuel', max_digits=14, decimal_places=2,
                                 validators=[MinValueValidator(Decimal('0'))])
    currency = models.CharField('Devise', max_length=3, choices=CURRENCIES, default='USD')
    start_date = models.DateField('Prise de fonction')
    end_date = models.DateField('Fin de contrat', null=True, blank=True)
    expires_on = models.DateField("Offre valable jusqu'au")
    terms = models.TextField('Conditions', blank=True)
    status = models.CharField('Statut', max_length=15, choices=STATUS, default='draft', editable=False)
    approved_by = models.ForeignKey(USER, on_delete=models.SET_NULL, null=True, blank=True, editable=False,
                                    related_name='+', verbose_name='Approuvée par')
    responded_at = models.DateTimeField('Réponse le', null=True, blank=True, editable=False)
    response_note = models.CharField('Message du candidat', max_length=500, blank=True, editable=False)

    class Meta:
        ordering = ['-created_at']
        verbose_name = "Offre d'embauche"
        verbose_name_plural = "Offres d'embauche"

    def __str__(self):
        return f'{self.position} — {self.candidacy}'

    @property
    def is_answerable(self):
        return self.status == 'sent' and self.expires_on >= timezone.localdate()

    def clean(self):
        if self.contract_type in ('cdd', 'internship') and not self.end_date:
            raise ValidationError({'end_date': 'Une date de fin est requise pour ce type de contrat.'})
        if self.end_date and self.start_date and self.end_date < self.start_date:
            raise ValidationError({'end_date': 'La fin doit suivre le début.'})
