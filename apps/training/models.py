import secrets
from decimal import Decimal

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import FileExtensionValidator, MaxValueValidator, MinValueValidator, RegexValidator
from django.db import models
from django.utils import timezone

from apps.organization.models import Stamped
from apps.core.utils.validators import validate_document_size, validate_file_signature

USER = settings.AUTH_USER_MODEL
ALPHABET = 'ABCDEFGHJKMNPQRSTUVWXYZ23456789'      # no 0/O, 1/I/L


class Program(Stamped):
    LEVELS = [('beginner', 'Débutant'), ('intermediate', 'Intermédiaire'), ('advanced', 'Avancé')]
    title = models.CharField('Titre', max_length=200)
    slug = models.SlugField('Identifiant', max_length=120, unique=True)
    summary = models.CharField('Résumé', max_length=300)
    description = models.TextField('Description', blank=True)
    level = models.CharField('Niveau', max_length=20, choices=LEVELS, default='beginner')
    objectives = models.TextField('Compétences acquises', blank=True, help_text='Une ligne par compétence.')
    is_public = models.BooleanField('Publié sur le site', default=False)

    class Meta:
        ordering = ['title']
        verbose_name = 'Programme'
        verbose_name_plural = 'Programmes'

    def __str__(self):
        return self.title

    @property
    def hours(self):
        return sum(self.courses.values_list('hours', flat=True))


class Course(Stamped):
    program = models.ForeignKey(Program, on_delete=models.CASCADE, related_name='courses', verbose_name='Programme')
    title = models.CharField('Titre', max_length=200)
    order = models.PositiveSmallIntegerField('Ordre', default=1)
    hours = models.PositiveSmallIntegerField('Heures', default=1)
    description = models.TextField('Contenu', blank=True)

    class Meta:
        ordering = ['program', 'order']
        verbose_name = 'Cours'
        verbose_name_plural = 'Cours'

    def __str__(self):
        return self.title


class TrainingResource(Stamped):
    course = models.ForeignKey(Course, on_delete=models.CASCADE, related_name='resources', verbose_name='Cours')
    title = models.CharField('Titre', max_length=200)
    file = models.FileField('Fichier', upload_to='training/resources/', blank=True, validators=[
        FileExtensionValidator(['pdf', 'docx', 'pptx', 'xlsx', 'zip', 'png', 'jpg', 'jpeg']), validate_document_size, validate_file_signature])
    url = models.URLField('Lien', blank=True)

    class Meta:
        ordering = ['course', 'title']
        verbose_name = 'Support'
        verbose_name_plural = 'Supports'

    def __str__(self):
        return self.title

    def clean(self):
        if not self.file and not self.url:
            raise ValidationError('Ajoutez un fichier ou un lien.')


class Instructor(Stamped):
    user = models.OneToOneField(USER, on_delete=models.SET_NULL, null=True, blank=True, related_name='instructor', verbose_name='Compte')
    full_name = models.CharField('Nom complet', max_length=200)
    email = models.EmailField('E-mail', blank=True)
    expertise = models.CharField('Expertise', max_length=300, blank=True)
    is_active = models.BooleanField('Actif', default=True)

    class Meta:
        ordering = ['full_name']
        verbose_name = 'Formateur'
        verbose_name_plural = 'Formateurs'

    def __str__(self):
        return self.full_name


class TrainingCohort(Stamped):
    STATUS = [('planned', 'Planifiée'), ('open', 'Inscriptions ouvertes'), ('in_progress', 'En cours'), ('completed', 'Terminée'), ('cancelled', 'Annulée')]
    MODES = [('onsite', 'Présentiel'), ('online', 'En ligne'), ('hybrid', 'Hybride')]
    program = models.ForeignKey(Program, on_delete=models.PROTECT, related_name='cohorts', verbose_name='Programme')
    name = models.CharField('Session', max_length=150)
    instructors = models.ManyToManyField(Instructor, blank=True, related_name='cohorts', verbose_name='Formateurs')
    start_date = models.DateField('Début')
    end_date = models.DateField('Fin')
    capacity = models.PositiveIntegerField('Places', default=20)
    mode = models.CharField('Format', max_length=20, choices=MODES, default='onsite')
    location = models.CharField('Lieu', max_length=200, blank=True)
    price = models.DecimalField('Prix (USD)', max_digits=10, decimal_places=2, default=0, validators=[MinValueValidator(Decimal('0'))])
    status = models.CharField('Statut', max_length=20, choices=STATUS, default='planned')

    class Meta:
        ordering = ['-start_date']
        verbose_name = 'Session de formation'
        verbose_name_plural = 'Sessions de formation'

    def __str__(self):
        return f'{self.program} — {self.name}'

    @property
    def seats_left(self):
        return max(self.capacity - self.enrollments.filter(status__in=('confirmed', 'completed')).count(), 0)

    @property
    def is_open(self):
        return self.status == 'open' and self.start_date >= timezone.localdate() and self.seats_left > 0

    def clean(self):
        if self.start_date and self.end_date and self.end_date < self.start_date:
            raise ValidationError({'end_date': 'La fin doit suivre le début.'})


class Participant(Stamped):
    full_name = models.CharField('Nom complet', max_length=200)
    email = models.EmailField('E-mail', unique=True)
    phone = models.CharField('Téléphone', max_length=50, blank=True)
    organization = models.CharField('Organisation', max_length=200, blank=True)
    user = models.OneToOneField(USER, on_delete=models.SET_NULL, null=True, blank=True, related_name='participant', verbose_name='Compte')

    class Meta:
        ordering = ['full_name']
        verbose_name = 'Participant'
        verbose_name_plural = 'Participants'

    def __str__(self):
        return self.full_name


class Enrollment(Stamped):
    STATUS = [('pending', 'À confirmer'), ('confirmed', 'Confirmée'), ('completed', 'Réussie'), ('failed', 'Non validée'), ('withdrawn', 'Abandon')]
    cohort = models.ForeignKey(TrainingCohort, on_delete=models.PROTECT, related_name='enrollments', verbose_name='Session')
    participant = models.ForeignKey(Participant, on_delete=models.PROTECT, related_name='enrollments', verbose_name='Participant')
    status = models.CharField('Statut', max_length=20, choices=STATUS, default='pending', editable=False)
    attendance_percent = models.PositiveSmallIntegerField('Assiduité (%)', null=True, blank=True, validators=[MaxValueValidator(100)])
    motivation = models.TextField('Motivation', blank=True)

    class Meta:
        ordering = ['-created_at']
        verbose_name = 'Inscription'
        verbose_name_plural = 'Inscriptions'
        constraints = [models.UniqueConstraint(fields=['cohort', 'participant'], name='training_unique_enrollment',
                                               violation_error_message='Cette personne est déjà inscrite à cette session.')]

    def __str__(self):
        return f'{self.participant} — {self.cohort}'

    @property
    def average(self):
        """Weighted mark out of 100, or None until something is graded."""
        results = [(r.score * 100 / r.assessment.max_score, r.assessment.weight) for r in self.results.select_related('assessment')]
        weight = sum(w for _, w in results)
        return round(sum(s * w for s, w in results) / weight, 1) if weight else None

    @property
    def missing_results(self):
        return self.cohort.assessments.exclude(results__enrollment=self).count()


class Assessment(Stamped):
    KINDS = [('quiz', 'Quiz'), ('exam', 'Examen'), ('project', 'Projet'), ('practical', 'Pratique')]
    cohort = models.ForeignKey(TrainingCohort, on_delete=models.CASCADE, related_name='assessments', verbose_name='Session')
    course = models.ForeignKey(Course, on_delete=models.SET_NULL, null=True, blank=True, related_name='assessments', verbose_name='Cours')
    title = models.CharField('Titre', max_length=200)
    kind = models.CharField('Type', max_length=20, choices=KINDS, default='exam')
    date = models.DateField('Date', null=True, blank=True)
    max_score = models.DecimalField('Note maximale', max_digits=6, decimal_places=2, default=20, validators=[MinValueValidator(Decimal('1'))])
    weight = models.PositiveSmallIntegerField('Coefficient', default=1, validators=[MinValueValidator(1)])

    class Meta:
        ordering = ['cohort', 'date']
        verbose_name = 'Évaluation'
        verbose_name_plural = 'Évaluations'

    def __str__(self):
        return self.title


class AssessmentResult(Stamped):
    assessment = models.ForeignKey(Assessment, on_delete=models.CASCADE, related_name='results', verbose_name='Évaluation')
    enrollment = models.ForeignKey(Enrollment, on_delete=models.CASCADE, related_name='results', verbose_name='Participant')
    score = models.DecimalField('Note', max_digits=6, decimal_places=2, validators=[MinValueValidator(Decimal('0'))])
    comment = models.CharField('Commentaire', max_length=255, blank=True)

    class Meta:
        ordering = ['assessment', 'enrollment__participant__full_name']
        verbose_name = 'Résultat'
        verbose_name_plural = 'Résultats'
        constraints = [models.UniqueConstraint(fields=['assessment', 'enrollment'], name='training_unique_result',
                                               violation_error_message='Cette note est déjà saisie.')]

    def __str__(self):
        return f'{self.enrollment.participant} : {self.score}'

    def clean(self):
        if self.assessment_id and self.enrollment_id:
            if self.assessment.cohort_id != self.enrollment.cohort_id:
                raise ValidationError({'enrollment': 'Ce participant suit une autre session.'})
            if self.score is not None and self.score > self.assessment.max_score:
                raise ValidationError({'score': f'La note maximale est {self.assessment.max_score}.'})


class CertificateTemplate(Stamped):
    name = models.CharField('Nom', max_length=150, unique=True)
    heading = models.CharField('Titre imprimé', max_length=150, default='Certificat de réussite')
    body = models.TextField('Texte', default='a suivi avec succès le programme « {programme} » ({heures} heures), du {debut} au {fin}.',
                            help_text='Champs : {programme}, {heures}, {debut}, {fin}, {session}.')
    signatory_name = models.CharField('Signataire', max_length=150)
    signatory_title = models.CharField('Fonction du signataire', max_length=150)
    accent = models.CharField('Couleur', max_length=7, default='#B8860B', validators=[RegexValidator(r'^#[0-9A-Fa-f]{6}$', 'Ex. #B8860B')])
    is_default = models.BooleanField('Modèle par défaut', default=False)

    class Meta:
        ordering = ['name']
        verbose_name = 'Modèle de certificat'
        verbose_name_plural = 'Modèles de certificat'

    def __str__(self):
        return self.name

    def clean(self):
        try:
            self.body.format(programme='', heures='', debut='', fin='', session='')
        except (KeyError, IndexError, ValueError, AttributeError) as error:
            raise ValidationError({'body': 'Ce texte contient un champ inconnu.'}) from error


def new_number():
    return f'CGA-F-{timezone.localdate().year}-' + ''.join(secrets.choice(ALPHABET) for _ in range(8))


class TrainingCertificate(Stamped):
    """Name, title and text are frozen at issue: later edits do not alter it."""
    STATUS = [('issued', 'Valide'), ('revoked', 'Révoqué')]
    number = models.CharField('Numéro', max_length=40, unique=True, default=new_number, editable=False)
    enrollment = models.OneToOneField(Enrollment, on_delete=models.PROTECT, related_name='certificate', verbose_name='Inscription')
    template = models.ForeignKey(CertificateTemplate, on_delete=models.PROTECT, related_name='certificates', verbose_name='Modèle')
    recipient_name = models.CharField('Titulaire', max_length=200)
    title = models.CharField('Formation', max_length=200)
    body = models.TextField('Texte')
    issued_on = models.DateField('Délivré le', default=timezone.localdate)
    status = models.CharField('Statut', max_length=20, choices=STATUS, default='issued')
    revoked_at = models.DateTimeField('Révoqué le', null=True, blank=True)
    revoked_reason = models.CharField('Motif de révocation', max_length=255, blank=True)

    class Meta:
        ordering = ['-issued_on', '-pk']
        verbose_name = 'Certificat de formation'
        verbose_name_plural = 'Certificats de formation'

    def __str__(self):
        return f'{self.number} — {self.recipient_name}'
