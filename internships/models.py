import uuid

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import FileExtensionValidator, MinValueValidator, MaxValueValidator
from django.db import models
from django.urls import reverse
from django.utils import timezone
from django.utils.text import slugify


def validate_document_size(file):
    max_size = 8 * 1024 * 1024
    if file and file.size > max_size:
        raise ValidationError('Le fichier ne doit pas dépasser 8 Mo.')


class AuditModel(models.Model):
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='Créé le')
    updated_at = models.DateTimeField(auto_now=True, verbose_name='Mis à jour le')
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='%(app_label)s_%(class)s_created',
        verbose_name='Créé par',
    )
    updated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='%(app_label)s_%(class)s_updated',
        verbose_name='Mis à jour par',
    )

    class Meta:
        abstract = True


class Department(AuditModel):
    name = models.CharField(max_length=160, unique=True, verbose_name='Nom')
    slug = models.SlugField(max_length=180, unique=True, blank=True)
    description = models.TextField(blank=True, verbose_name='Description')
    is_active = models.BooleanField(default=True, verbose_name='Actif')

    class Meta:
        ordering = ['name']
        verbose_name = 'Département'
        verbose_name_plural = 'Départements'
        indexes = [
            models.Index(fields=['slug']),
            models.Index(fields=['is_active', 'name']),
        ]

    def __str__(self):
        return self.name

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.name)
        super().save(*args, **kwargs)


class InternshipCategory(AuditModel):
    name = models.CharField(max_length=160, unique=True, verbose_name='Nom')
    slug = models.SlugField(max_length=180, unique=True, blank=True)
    description = models.TextField(blank=True, verbose_name='Description')
    is_active = models.BooleanField(default=True, verbose_name='Actif')

    class Meta:
        ordering = ['name']
        verbose_name = 'Type de stage'
        verbose_name_plural = 'Types de stage'
        indexes = [
            models.Index(fields=['slug']),
            models.Index(fields=['is_active', 'name']),
        ]

    def __str__(self):
        return self.name

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.name)
        super().save(*args, **kwargs)


class Internship(AuditModel):
    STATUS_CHOICES = [
        ('draft', 'Brouillon'),
        ('published', 'Publié'),
        ('closed', 'Fermé'),
        ('archived', 'Archivé'),
    ]
    WORK_MODE_CHOICES = [
        ('remote', 'À distance'),
        ('hybrid', 'Hybride'),
        ('onsite', 'Présentiel'),
    ]

    title = models.CharField(max_length=220, verbose_name='Titre')
    slug = models.SlugField(max_length=240, unique=True, blank=True)
    category = models.ForeignKey(InternshipCategory, on_delete=models.PROTECT, related_name='internships', verbose_name='Type')
    department = models.ForeignKey(Department, on_delete=models.PROTECT, related_name='internships', verbose_name='Département')
    cover_image = models.ImageField(upload_to='internships/covers/', blank=True, null=True, verbose_name='Image')
    duration = models.CharField(max_length=100, verbose_name='Durée')
    location = models.CharField(max_length=160, default='Bukavu, RDC', verbose_name='Localisation')
    work_mode = models.CharField(max_length=20, choices=WORK_MODE_CHOICES, default='hybrid', verbose_name='Mode')
    available_positions = models.PositiveIntegerField(default=1, validators=[MinValueValidator(1)], verbose_name='Places disponibles')
    description = models.TextField(verbose_name='Description')
    responsibilities = models.TextField(verbose_name='Responsabilités')
    requirements = models.TextField(verbose_name='Prérequis')
    benefits = models.TextField(blank=True, verbose_name='Avantages')
    required_skills = models.CharField(max_length=500, blank=True, verbose_name='Compétences requises')
    tags = models.CharField(max_length=300, blank=True, verbose_name='Tags')
    deadline = models.DateField(verbose_name='Date limite')
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='draft', verbose_name='Statut')
    published_at = models.DateTimeField(null=True, blank=True, verbose_name='Publié le')

    class Meta:
        ordering = ['-published_at', '-created_at']
        verbose_name = 'Stage'
        verbose_name_plural = 'Stages'
        indexes = [
            models.Index(fields=['slug']),
            models.Index(fields=['status', 'deadline']),
            models.Index(fields=['department', 'status']),
            models.Index(fields=['category', 'status']),
        ]

    def __str__(self):
        return self.title

    def save(self, *args, **kwargs):
        if not self.slug:
            base = slugify(self.title) or 'stage'
            self.slug = base
            counter = 1
            while Internship.objects.filter(slug=self.slug).exclude(pk=self.pk).exists():
                self.slug = f'{base}-{counter}'
                counter += 1
        if self.status == 'published' and not self.published_at:
            self.published_at = timezone.now()
        super().save(*args, **kwargs)

    @property
    def is_open(self):
        return self.status == 'published' and self.deadline >= timezone.localdate()

    @property
    def skills_list(self):
        return [item.strip() for item in self.required_skills.split(',') if item.strip()]

    @property
    def tags_list(self):
        return [item.strip() for item in self.tags.split(',') if item.strip()]

    def get_absolute_url(self):
        return reverse('internships:detail', kwargs={'slug': self.slug})


class Application(AuditModel):
    STATUS_CHOICES = [
        ('submitted', 'Soumise'),
        ('screening', 'Présélection'),
        ('interview', 'Entretien programmé'),
        ('accepted', 'Acceptée'),
        ('rejected', 'Rejetée'),
        ('withdrawn', 'Retirée'),
    ]

    internship = models.ForeignKey(Internship, on_delete=models.CASCADE, related_name='applications', verbose_name='Stage')
    applicant = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name='internship_applications')
    first_name = models.CharField(max_length=120, verbose_name='Prénom')
    last_name = models.CharField(max_length=120, verbose_name='Nom')
    email = models.EmailField(verbose_name='Email')
    phone = models.CharField(max_length=60, blank=True, verbose_name='Téléphone')
    country = models.CharField(max_length=120, verbose_name='Pays')
    city = models.CharField(max_length=120, verbose_name='Ville')
    university = models.CharField(max_length=180, verbose_name='Université')
    faculty = models.CharField(max_length=180, blank=True, verbose_name='Faculté')
    degree = models.CharField(max_length=180, blank=True, verbose_name='Diplôme')
    graduation_year = models.PositiveIntegerField(null=True, blank=True, validators=[MinValueValidator(2000), MaxValueValidator(2100)], verbose_name='Année de diplomation')
    skills = models.TextField(verbose_name='Compétences')
    experience = models.TextField(blank=True, verbose_name='Expérience')
    motivation = models.TextField(verbose_name='Motivation')
    availability = models.CharField(max_length=180, verbose_name='Disponibilité')
    github = models.URLField(blank=True, verbose_name='GitHub')
    linkedin = models.URLField(blank=True, verbose_name='LinkedIn')
    portfolio = models.URLField(blank=True, verbose_name='Portfolio')
    resume = models.FileField(upload_to='internships/applications/resumes/', validators=[FileExtensionValidator(['pdf', 'doc', 'docx']), validate_document_size], verbose_name='CV')
    cover_letter = models.FileField(upload_to='internships/applications/cover_letters/', blank=True, null=True, validators=[FileExtensionValidator(['pdf', 'doc', 'docx']), validate_document_size], verbose_name='Lettre de motivation')
    transcript = models.FileField(upload_to='internships/applications/transcripts/', blank=True, null=True, validators=[FileExtensionValidator(['pdf', 'jpg', 'jpeg', 'png']), validate_document_size], verbose_name='Relevé de notes')
    additional_files = models.FileField(upload_to='internships/applications/additional/', blank=True, null=True, validators=[FileExtensionValidator(['pdf', 'zip', 'doc', 'docx', 'jpg', 'jpeg', 'png']), validate_document_size], verbose_name='Fichiers additionnels')
    consent = models.BooleanField(default=False, verbose_name='Consentement')
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='submitted', verbose_name='Statut')
    internal_notes = models.TextField(blank=True, verbose_name='Notes internes')

    class Meta:
        ordering = ['-created_at']
        verbose_name = 'Candidature stage'
        verbose_name_plural = 'Candidatures stage'
        constraints = [
            models.UniqueConstraint(fields=['internship', 'email'], name='unique_application_per_email_internship'),
        ]
        indexes = [
            models.Index(fields=['email']),
            models.Index(fields=['status', 'created_at']),
            models.Index(fields=['internship', 'status']),
        ]

    def __str__(self):
        return f'{self.full_name} - {self.internship.title}'

    @property
    def full_name(self):
        return f'{self.first_name} {self.last_name}'.strip()


class Mentor(AuditModel):
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='mentor_profile', verbose_name='Utilisateur')
    department = models.ForeignKey(Department, on_delete=models.SET_NULL, null=True, blank=True, related_name='mentors')
    title = models.CharField(max_length=160, blank=True, verbose_name='Titre')
    expertise = models.CharField(max_length=300, blank=True, verbose_name='Expertise')
    bio = models.TextField(blank=True, verbose_name='Bio')
    is_active = models.BooleanField(default=True, verbose_name='Actif')

    class Meta:
        ordering = ['user__first_name', 'user__last_name']
        verbose_name = 'Mentor'
        verbose_name_plural = 'Mentors'
        indexes = [
            models.Index(fields=['is_active']),
            models.Index(fields=['department']),
        ]

    def __str__(self):
        return self.user.get_full_name() or self.user.username


class Intern(AuditModel):
    STATUS_CHOICES = [
        ('active', 'Actif'),
        ('completed', 'Terminé'),
        ('suspended', 'Suspendu'),
        ('withdrawn', 'Retiré'),
    ]

    application = models.OneToOneField(Application, on_delete=models.SET_NULL, null=True, blank=True, related_name='intern_profile')
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name='intern_profiles')
    internship = models.ForeignKey(Internship, on_delete=models.PROTECT, related_name='interns')
    mentor = models.ForeignKey(Mentor, on_delete=models.SET_NULL, null=True, blank=True, related_name='interns')
    slug = models.SlugField(max_length=220, unique=True, blank=True)
    full_name = models.CharField(max_length=180, verbose_name='Nom complet')
    university = models.CharField(max_length=180, blank=True, verbose_name='Université')
    country = models.CharField(max_length=120, blank=True, verbose_name='Pays')
    photo = models.ImageField(upload_to='internships/interns/photos/', blank=True, null=True, verbose_name='Photo')
    banner = models.ImageField(upload_to='internships/interns/banners/', blank=True, null=True, verbose_name='Bannière')
    bio = models.TextField(blank=True, verbose_name='Biographie')
    skills = models.CharField(max_length=500, blank=True, verbose_name='Compétences')
    projects = models.TextField(blank=True, verbose_name='Projets')
    achievements = models.TextField(blank=True, verbose_name='Réalisations')
    gallery = models.JSONField(default=list, blank=True, verbose_name='Galerie')
    github = models.URLField(blank=True)
    linkedin = models.URLField(blank=True)
    portfolio = models.URLField(blank=True)
    start_date = models.DateField(verbose_name='Début')
    end_date = models.DateField(verbose_name='Fin')
    completion_percentage = models.PositiveIntegerField(default=0, validators=[MaxValueValidator(100)], verbose_name='Progression')
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='active', verbose_name='Statut')
    is_public = models.BooleanField(default=True, verbose_name='Visible publiquement')

    class Meta:
        ordering = ['full_name']
        verbose_name = 'Stagiaire'
        verbose_name_plural = 'Stagiaires'
        indexes = [
            models.Index(fields=['slug']),
            models.Index(fields=['status', 'is_public']),
            models.Index(fields=['internship', 'status']),
            models.Index(fields=['mentor', 'status']),
        ]

    def __str__(self):
        return self.full_name

    def save(self, *args, **kwargs):
        if not self.slug:
            base = slugify(self.full_name) or 'stagiaire'
            self.slug = base
            counter = 1
            while Intern.objects.filter(slug=self.slug).exclude(pk=self.pk).exists():
                self.slug = f'{base}-{counter}'
                counter += 1
        super().save(*args, **kwargs)

    @property
    def skills_list(self):
        return [item.strip() for item in self.skills.split(',') if item.strip()]

    def get_absolute_url(self):
        return reverse('internships:intern_profile', kwargs={'slug': self.slug})


class WeeklyReport(AuditModel):
    intern = models.ForeignKey(Intern, on_delete=models.CASCADE, related_name='weekly_reports')
    week_start = models.DateField(verbose_name='Début semaine')
    week_end = models.DateField(verbose_name='Fin semaine')
    summary = models.TextField(verbose_name='Résumé')
    completed_tasks = models.TextField(blank=True, verbose_name='Tâches terminées')
    blockers = models.TextField(blank=True, verbose_name='Blocages')
    next_steps = models.TextField(blank=True, verbose_name='Prochaines étapes')
    attendance_days = models.DecimalField(max_digits=4, decimal_places=1, default=0, verbose_name='Présence')
    mentor_feedback = models.TextField(blank=True, verbose_name='Feedback mentor')
    submitted_at = models.DateTimeField(null=True, blank=True, verbose_name='Soumis le')

    class Meta:
        ordering = ['-week_start']
        verbose_name = 'Rapport hebdomadaire'
        verbose_name_plural = 'Rapports hebdomadaires'
        constraints = [
            models.UniqueConstraint(fields=['intern', 'week_start'], name='unique_weekly_report_per_intern'),
        ]
        indexes = [
            models.Index(fields=['intern', 'week_start']),
            models.Index(fields=['submitted_at']),
        ]

    def __str__(self):
        return f'{self.intern} - {self.week_start:%d/%m/%Y}'


class Task(AuditModel):
    STATUS_CHOICES = [
        ('todo', 'À faire'),
        ('in_progress', 'En cours'),
        ('review', 'En revue'),
        ('done', 'Terminé'),
        ('blocked', 'Bloqué'),
    ]

    intern = models.ForeignKey(Intern, on_delete=models.CASCADE, related_name='tasks')
    title = models.CharField(max_length=220, verbose_name='Titre')
    description = models.TextField(blank=True, verbose_name='Description')
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='todo')
    due_date = models.DateField(null=True, blank=True, verbose_name='Échéance')
    completed_at = models.DateTimeField(null=True, blank=True, verbose_name='Terminé le')
    mentor_feedback = models.TextField(blank=True, verbose_name='Feedback mentor')

    class Meta:
        ordering = ['status', 'due_date', 'title']
        verbose_name = 'Tâche'
        verbose_name_plural = 'Tâches'
        indexes = [
            models.Index(fields=['intern', 'status']),
            models.Index(fields=['due_date']),
        ]

    def __str__(self):
        return self.title


class Evaluation(AuditModel):
    intern = models.ForeignKey(Intern, on_delete=models.CASCADE, related_name='evaluations')
    mentor = models.ForeignKey(Mentor, on_delete=models.SET_NULL, null=True, blank=True, related_name='evaluations')
    title = models.CharField(max_length=180, default='Évaluation finale')
    technical_score = models.PositiveIntegerField(default=0, validators=[MaxValueValidator(100)])
    communication_score = models.PositiveIntegerField(default=0, validators=[MaxValueValidator(100)])
    autonomy_score = models.PositiveIntegerField(default=0, validators=[MaxValueValidator(100)])
    feedback = models.TextField(verbose_name='Feedback')
    recommendation = models.TextField(blank=True, verbose_name='Recommandation')
    is_final = models.BooleanField(default=False, verbose_name='Finale')

    class Meta:
        ordering = ['-created_at']
        verbose_name = 'Évaluation'
        verbose_name_plural = 'Évaluations'
        indexes = [
            models.Index(fields=['intern', 'is_final']),
            models.Index(fields=['mentor', 'created_at']),
        ]

    def __str__(self):
        return f'{self.title} - {self.intern}'

    @property
    def average_score(self):
        return round((self.technical_score + self.communication_score + self.autonomy_score) / 3, 2)


class Certificate(AuditModel):
    STATUS_CHOICES = [
        ('draft', 'Brouillon'),
        ('issued', 'Émis'),
        ('revoked', 'Révoqué'),
    ]

    intern = models.OneToOneField(Intern, on_delete=models.CASCADE, related_name='certificate')
    certificate_number = models.CharField(max_length=40, unique=True, blank=True, verbose_name='Numéro')
    uuid = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    issue_date = models.DateField(default=timezone.localdate, verbose_name='Date émission')
    authorized_signature = models.CharField(max_length=180, blank=True, verbose_name='Signature autorisée')
    verification_url = models.URLField(blank=True, verbose_name='URL de vérification')
    pdf = models.FileField(upload_to='internships/certificates/', blank=True, null=True, verbose_name='PDF')
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='issued')
    emailed_at = models.DateTimeField(null=True, blank=True, verbose_name='Envoyé le')

    class Meta:
        ordering = ['-issue_date', '-created_at']
        verbose_name = 'Certificat'
        verbose_name_plural = 'Certificats'
        indexes = [
            models.Index(fields=['certificate_number']),
            models.Index(fields=['uuid']),
            models.Index(fields=['status', 'issue_date']),
        ]

    def __str__(self):
        return f'{self.certificate_number} - {self.intern.full_name}'

    def save(self, *args, **kwargs):
        if not self.certificate_number:
            year = timezone.localdate().year
            prefix = f'CGA-INT-{year}-'
            last = Certificate.objects.filter(certificate_number__startswith=prefix).order_by('-certificate_number').first()
            next_number = 1
            if last:
                try:
                    next_number = int(last.certificate_number.split('-')[-1]) + 1
                except (TypeError, ValueError):
                    next_number = 1
            self.certificate_number = f'{prefix}{next_number:04d}'
        super().save(*args, **kwargs)

    def get_verify_url(self):
        return reverse('internships:certificate_verify_result', kwargs={'uuid': self.uuid})


class CertificateVerification(AuditModel):
    certificate = models.ForeignKey(Certificate, on_delete=models.SET_NULL, null=True, blank=True, related_name='verifications')
    query = models.CharField(max_length=120, verbose_name='Recherche')
    is_valid = models.BooleanField(default=False, verbose_name='Valide')
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    user_agent = models.CharField(max_length=300, blank=True)

    class Meta:
        ordering = ['-created_at']
        verbose_name = 'Vérification certificat'
        verbose_name_plural = 'Vérifications certificat'
        indexes = [
            models.Index(fields=['query']),
            models.Index(fields=['is_valid', 'created_at']),
        ]

    def __str__(self):
        return f'{self.query} - {"valide" if self.is_valid else "invalide"}'
