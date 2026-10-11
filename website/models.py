import uuid

from django.core.exceptions import ValidationError
from django.core.validators import FileExtensionValidator, MaxValueValidator, MinValueValidator
from django.db import models
from django.conf import settings
from django.utils import timezone
from django.db.models import JSONField
from django.urls import reverse


def validate_document_size(file):
    max_size = 8 * 1024 * 1024
    if file and file.size > max_size:
        raise ValidationError('Le fichier ne doit pas dépasser 8 Mo.')

class HomePage(models.Model):
    """
    Contenu de la page d'accueil (editable via admin)
    """
    hero_title = models.CharField(max_length=200, default='Le Code pour une Croissance Vivante')
    hero_subtitle = models.TextField()
    hero_image = models.ImageField(upload_to='homepage/', blank=True, null=True)
    
    about_title = models.CharField(max_length=200, default='Qui sommes-nous?')
    about_text = models.TextField()
    
    is_active = models.BooleanField(default=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        verbose_name = 'Page d\'accueil'
        verbose_name_plural = 'Pages d\'accueil'
    
    def __str__(self):
        return "Page d'accueil CGA"

    @property
    def hero_title_fr(self):
        return self.hero_title

    @property
    def hero_title_en(self):
        return self.hero_title

    @property
    def hero_subtitle_fr(self):
        return self.hero_subtitle

    @property
    def hero_subtitle_en(self):
        return self.hero_subtitle

    @property
    def about_title_fr(self):
        return self.about_title

    @property
    def about_title_en(self):
        return self.about_title

    @property
    def about_text_fr(self):
        return self.about_text

    @property
    def about_text_en(self):
        return self.about_text


class Testimonial(models.Model):
    """
    Témoignages clients
    """
    client_name = models.CharField(max_length=200)
    client_company = models.CharField(max_length=200, blank=True)
    client_position = models.CharField(max_length=100, blank=True)
    testimonial = models.TextField()
    photo = models.ImageField(upload_to='testimonials/', blank=True, null=True)
    rating = models.IntegerField(default=5, choices=[(i, i) for i in range(1, 6)])
    is_featured = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        ordering = ['-is_featured', '-created_at']
    
    def __str__(self):
        return f"{self.client_name} - {self.client_company}"

    @property
    def testimonial_fr(self):
        return self.testimonial

    @property
    def testimonial_en(self):
        return self.testimonial


class TeamMember(models.Model):
    """
    Membres de l'équipe CGA
    """
    name = models.CharField(max_length=200)
    position = models.CharField(max_length=100)
    bio = models.TextField(blank=True)
    photo = models.ImageField(upload_to='team/')
    email = models.EmailField(blank=True)
    linkedin = models.URLField(blank=True)
    order = models.IntegerField(default=0)
    is_active = models.BooleanField(default=True)
    
    class Meta:
        ordering = ['order', 'name']
    
    def __str__(self):
        return f"{self.name} - {self.position}"

    @property
    def position_fr(self):
        return self.position

    @property
    def position_en(self):
        return self.position

    @property
    def bio_fr(self):
        return self.bio

    @property
    def bio_en(self):
        return self.bio


class NewsletterSubscription(models.Model):
    """
    Abonnements à la newsletter
    """
    SOURCE_CHOICES = [
        ('manual', 'Inscription manuelle'),
        ('newsletter_form', 'Formulaire newsletter'),
        ('website_contact', 'Formulaire de contact'),
        ('quote_request', 'Demande de devis'),
        ('client_record', 'Fiche client'),
        ('job_application', 'Candidature emploi'),
    ]

    STATUS_CHOICES = [
        ('pending', 'En attente de confirmation'),
        ('active', 'Actif'),
        ('unsubscribed', 'Désabonné'),
    ]

    email = models.EmailField(unique=True)
    name = models.CharField(max_length=200, blank=True)
    phone = models.CharField(max_length=50, blank=True)
    source = models.CharField(max_length=30, choices=SOURCE_CHOICES, default='manual')
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending', verbose_name='Statut')
    token = models.UUIDField(default=uuid.uuid4, editable=False, verbose_name='Token de désabonnement',
                             help_text='Utilisé pour le lien de désabonnement', db_index=True)
    subscribed_at = models.DateTimeField(auto_now_add=True, verbose_name='Abonné le')
    confirmed_at = models.DateTimeField(null=True, blank=True, verbose_name='Confirmé le')
    unsubscribed_at = models.DateTimeField(null=True, blank=True, verbose_name='Désabonné le')

    class Meta:
        ordering = ['-subscribed_at']
        verbose_name = 'Abonné newsletter'
        verbose_name_plural = 'Abonnés newsletter'

    def __str__(self):
        return self.email

    def get_unsubscribe_url(self):
        return reverse('website:newsletter_unsubscribe', kwargs={'token': self.token})

    def get_confirm_url(self):
        return reverse('website:newsletter_confirm', kwargs={'token': self.token})

    @property
    def is_active(self):
        return self.status == 'active'

    def confirm(self):
        self.status = 'active'
        self.confirmed_at = timezone.now()
        self.save(update_fields=['status', 'confirmed_at'])

    def unsubscribe(self):
        self.status = 'unsubscribed'
        self.unsubscribed_at = timezone.now()
        self.save(update_fields=['status', 'unsubscribed_at'])

    @classmethod
    def subscribe(cls, email, name='', phone='', source='manual', auto_confirm=False):
        """
        Create or refresh a newsletter subscription.

        If auto_confirm is True (e.g. manual imports), the subscription is
        immediately active. Otherwise it starts as 'pending' (double opt-in).
        """
        cleaned_email = (email or '').strip().lower()
        if not cleaned_email:
            return None

        defaults = {
            'status': 'active' if auto_confirm else 'pending',
            'source': source or 'manual',
            'confirmed_at': timezone.now() if auto_confirm else None,
        }
        if name:
            defaults['name'] = name.strip()
        if phone:
            defaults['phone'] = phone.strip()

        subscription, created = cls.objects.get_or_create(
            email=cleaned_email,
            defaults=defaults,
        )

        if not created:
            changed = False
            if subscription.status in ('unsubscribed',):
                subscription.status = 'active' if auto_confirm else 'pending'
                subscription.unsubscribed_at = None
                if auto_confirm:
                    subscription.confirmed_at = timezone.now()
                changed = True

            for field, value in defaults.items():
                if value and getattr(subscription, field) != value:
                    setattr(subscription, field, value)
                    changed = True

            if changed:
                subscription.save()

        return subscription


class Contact(models.Model):
    """
    Système de contact interne (messages des visiteurs)
    """
    STATUS_CHOICES = [
        ('new', 'Nouveau'),
        ('in_progress', 'En cours'),
        ('resolved', 'Résolu'),
        ('closed', 'Fermé'),
    ]
    
    PRIORITY_CHOICES = [
        ('low', 'Basse'),
        ('medium', 'Moyenne'),
        ('high', 'Haute'),
        ('urgent', 'Urgente'),
    ]
    
    name = models.CharField(max_length=200, verbose_name='Nom')
    email = models.EmailField(verbose_name='Email')
    phone = models.CharField(max_length=50, blank=True, verbose_name='Téléphone')
    subject = models.CharField(max_length=300, verbose_name='Sujet')
    message = models.TextField(verbose_name='Message')
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='new', verbose_name='Statut')
    priority = models.CharField(max_length=20, choices=PRIORITY_CHOICES, default='medium', verbose_name='Priorité')
    assigned_to = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name='assigned_contacts', verbose_name='Assigné à')
    notes = models.TextField(blank=True, verbose_name='Notes internes')
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='Créé le')
    updated_at = models.DateTimeField(auto_now=True, verbose_name='Mis à jour le')
    resolved_at = models.DateTimeField(null=True, blank=True, verbose_name='Résolu le')
    
    class Meta:
        ordering = ['-created_at']
        verbose_name = 'Contact'
        verbose_name_plural = 'Contacts'
    
    def __str__(self):
        return f"{self.name} - {self.subject}"

    def save(self, *args, **kwargs):
        is_new = self.pk is None
        super().save(*args, **kwargs)
        if is_new:
            NewsletterSubscription.subscribe(
                email=self.email,
                name=self.name,
                phone=self.phone,
                source='website_contact',
            )


class Quote(models.Model):
    """
    Demandes de devis
    """
    STATUS_CHOICES = [
        ('pending', 'En attente'),
        ('reviewing', 'En révision'),
        ('sent', 'Envoyé'),
        ('accepted', 'Accepté'),
        ('rejected', 'Rejeté'),
        ('expired', 'Expiré'),
    ]
    
    # Informations client
    company_name = models.CharField(max_length=300, verbose_name='Nom de l\'entreprise')
    contact_name = models.CharField(max_length=200, verbose_name='Nom du contact')
    email = models.EmailField(verbose_name='Email')
    phone = models.CharField(max_length=50, verbose_name='Téléphone')
    
    # Informations projet
    service = models.ForeignKey('services.Service', on_delete=models.SET_NULL, null=True, blank=True, verbose_name='Service demandé')
    project_title = models.CharField(max_length=300, verbose_name='Titre du projet')
    project_description = models.TextField(verbose_name='Description du projet')
    budget_range = models.CharField(max_length=100, blank=True, verbose_name='Budget estimé')
    deadline = models.DateField(null=True, blank=True, verbose_name='Date limite souhaitée')
    
    # Informations techniques
    requirements = models.TextField(blank=True, verbose_name='Exigences spécifiques')
    attachments = models.FileField(
        upload_to='quotes/attachments/', null=True, blank=True, verbose_name='Fichiers joints',
        validators=[
            FileExtensionValidator(allowed_extensions=[
                'pdf', 'doc', 'docx', 'xls', 'xlsx', 'png', 'jpg', 'jpeg', 'zip',
            ]),
            validate_document_size,
        ],
    )
    
    # Gestion
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending', verbose_name='Statut')
    assigned_to = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name='assigned_quotes', verbose_name='Assigné à')
    estimated_price = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True, verbose_name='Prix estimé')
    quote_document = models.FileField(
        upload_to='quotes/documents/', null=True, blank=True, verbose_name='Document de devis',
        validators=[
            FileExtensionValidator(allowed_extensions=['pdf']),
            validate_document_size,
        ],
    )
    notes = models.TextField(blank=True, verbose_name='Notes internes')
    
    # Dates
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='Créé le')
    updated_at = models.DateTimeField(auto_now=True, verbose_name='Mis à jour le')
    sent_at = models.DateTimeField(null=True, blank=True, verbose_name='Envoyé le')
    valid_until = models.DateField(null=True, blank=True, verbose_name='Valable jusqu\'au')
    
    class Meta:
        ordering = ['-created_at']
        verbose_name = 'Devis'
        verbose_name_plural = 'Devis'
    
    def __str__(self):
        return f"{self.company_name} - {self.project_title}"

    def save(self, *args, **kwargs):
        is_new = self.pk is None
        super().save(*args, **kwargs)
        if is_new:
            NewsletterSubscription.subscribe(
                email=self.email,
                name=self.contact_name,
                phone=self.phone,
                source='quote_request',
            )


class JobApplication(models.Model):
    """
    Candidatures emploi et stage reçues depuis le site public.
    Modèle unifié pour toutes les candidatures (jobs + internships).
    """
    APPLICATION_TYPE_CHOICES = [
        ('job', 'Emploi'),
        ('internship', 'Stage'),
    ]

    STATUS_CHOICES = [
        ('new', 'Nouvelle'),
        ('screening', 'Présélection'),
        ('interview', 'Entretien'),
        ('accepted', 'Acceptée'),
        ('rejected', 'Rejetée'),
        ('archived', 'Archivée'),
    ]

    EXPERIENCE_LEVEL_CHOICES = [
        ('student', 'Étudiant'),
        ('junior', 'Junior'),
        ('mid', 'Intermédiaire'),
        ('senior', 'Senior'),
    ]

    application_type = models.CharField(max_length=20, choices=APPLICATION_TYPE_CHOICES, default='job', verbose_name='Type')

    job = models.ForeignKey('JobListing', on_delete=models.SET_NULL, null=True, blank=True, related_name='job_applications', verbose_name='Annonce')
    applicant = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name='job_applications')

    photo = models.ImageField(upload_to='careers/photos/', blank=True, null=True, verbose_name='Photo de profil')
    full_name = models.CharField(max_length=200, verbose_name='Nom complet')
    first_name = models.CharField(max_length=120, blank=True, verbose_name='Prénom')
    last_name = models.CharField(max_length=120, blank=True, verbose_name='Nom')
    email = models.EmailField(verbose_name='Email')
    phone = models.CharField(max_length=50, blank=True, verbose_name='Téléphone')
    country = models.CharField(max_length=120, blank=True, verbose_name='Pays')
    city = models.CharField(max_length=120, blank=True, verbose_name='Ville')
    university = models.CharField(max_length=180, blank=True, verbose_name='Université')
    faculty = models.CharField(max_length=180, blank=True, verbose_name='Faculté')
    degree = models.CharField(max_length=180, blank=True, verbose_name='Diplôme')
    graduation_year = models.PositiveIntegerField(null=True, blank=True, validators=[MinValueValidator(2000), MaxValueValidator(2100)], verbose_name='Année de diplomation')

    skills = models.TextField(blank=True, verbose_name='Compétences')
    experience = models.TextField(blank=True, verbose_name='Expérience')
    availability = models.CharField(max_length=180, blank=True, verbose_name='Disponibilité')

    desired_position = models.CharField(max_length=200, verbose_name='Poste ou domaine souhaité')
    service_pole = models.CharField(max_length=100, blank=True, verbose_name='Pôle souhaité')
    experience_level = models.CharField(max_length=20, choices=EXPERIENCE_LEVEL_CHOICES, default='junior', verbose_name='Niveau')
    availability_date = models.DateField(null=True, blank=True, verbose_name='Disponibilité')

    github_url = models.URLField(blank=True, verbose_name='GitHub')
    portfolio_url = models.URLField(blank=True, verbose_name='Portfolio')
    linkedin_url = models.URLField(blank=True, verbose_name='LinkedIn')

    cover_letter = models.TextField(verbose_name='Motivation')
    cover_letter_file = models.FileField(upload_to='careers/cover_letters/', blank=True, null=True, validators=[FileExtensionValidator(['pdf', 'doc', 'docx']), validate_document_size], verbose_name='Lettre de motivation (fichier)')
    cv = models.FileField(upload_to='careers/cv/', null=True, blank=True, validators=[FileExtensionValidator(['pdf', 'doc', 'docx']), validate_document_size], verbose_name='CV')
    transcript = models.FileField(upload_to='careers/transcripts/', blank=True, null=True, validators=[FileExtensionValidator(['pdf', 'jpg', 'jpeg', 'png']), validate_document_size], verbose_name='Relevé de notes')
    additional_files = models.FileField(upload_to='careers/additional/', blank=True, null=True, validators=[FileExtensionValidator(['pdf', 'zip', 'doc', 'docx', 'jpg', 'jpeg', 'png']), validate_document_size], verbose_name='Fichiers additionnels')
    consent = models.BooleanField(default=False, verbose_name='Consentement')

    answers = JSONField(default=dict, blank=True, verbose_name='Réponses aux questions', help_text='Format: {"q1": "answer", "q2": ["option1", "option2"]}')

    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='new', verbose_name='Statut')
    assigned_to = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name='assigned_job_applications', verbose_name='Assigné à')
    notes = models.TextField(blank=True, verbose_name='Notes internes')
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='Créée le')
    updated_at = models.DateTimeField(auto_now=True, verbose_name='Mise à jour le')

    class Meta:
        ordering = ['-created_at']
        verbose_name = 'Candidature'
        verbose_name_plural = 'Candidatures'
        indexes = [
            models.Index(fields=['email']),
            models.Index(fields=['status', 'created_at']),
            models.Index(fields=['job', 'status']),
        ]

    def __str__(self):
        if self.job_id:
            return f"{self.full_name} - {self.job.title}"
        return f"{self.full_name} - {self.get_application_type_display()} - {self.desired_position}"

    @property
    def is_internship(self):
        return self.application_type == 'internship' or (self.job and self.job.is_internship)


class Newsletter(models.Model):
    """
    Newsletters envoyées aux abonnés
    """
    STATUS_CHOICES = [
        ('draft', 'Brouillon'),
        ('scheduled', 'Programmée'),
        ('sending', 'En envoi'),
        ('sent', 'Envoyée'),
        ('failed', 'Échouée'),
    ]
    
    title = models.CharField(max_length=300, verbose_name='Titre')
    subject = models.CharField(max_length=300, verbose_name='Objet Email')
    content_html = models.TextField(verbose_name='Contenu (HTML)')
    
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='draft', verbose_name='Statut')
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, verbose_name='Créée par')
    
    # Destination
    recipient_count = models.IntegerField(default=0, verbose_name='Nombre de destinataires')
    sent_count = models.IntegerField(default=0, verbose_name="Nombre d'envois réussis")
    failed_count = models.IntegerField(default=0, verbose_name="Nombre d'échecs")
    unsubscribed_count = models.IntegerField(default=0, verbose_name='Désabonnements')
    bounced_count = models.IntegerField(default=0, verbose_name='Rebonds')
    batch_size = models.IntegerField(default=50, verbose_name='Taille des lots',
                                     help_text='Nombre d\'emails envoyés par lot')

    # Dates
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='Créée le')
    updated_at = models.DateTimeField(auto_now=True, verbose_name='Mise à jour le')
    scheduled_at = models.DateTimeField(null=True, blank=True, verbose_name='Programmée pour')
    sent_at = models.DateTimeField(null=True, blank=True, verbose_name='Envoyée le')
    
    class Meta:
        ordering = ['-created_at']
        verbose_name = 'Newsletter'
        verbose_name_plural = 'Newsletters'
    
    def __str__(self):
        return f"{self.title} - {self.get_status_display()}"
    
    def get_active_subscribers(self):
        """Retourne les abonnés actifs"""
        return NewsletterSubscription.objects.filter(status='active')
    
    def update_recipient_count(self):
        """Met à jour le nombre de destinataires"""
        self.recipient_count = self.get_active_subscribers().count()
        self.save()


class NewsletterLog(models.Model):
    """
    Log d'envoi des newsletters (pour suivi/débogage)
    """
    newsletter = models.ForeignKey(Newsletter, on_delete=models.CASCADE, related_name='logs')
    subscriber = models.ForeignKey(NewsletterSubscription, on_delete=models.SET_NULL, null=True, blank=True, verbose_name='Abonné')
    email = models.EmailField()
    status = models.CharField(
        max_length=20,
        choices=[('success', 'Succès'), ('failed', 'Échoué'), ('bounced', 'Rebond'), ('unsubscribed', 'Désabonné')],
        default='failed'
    )
    error_message = models.TextField(blank=True)
    sent_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        verbose_name = 'Log Newsletter'
        verbose_name_plural = 'Logs Newsletter'
        ordering = ['-sent_at']
    
    def __str__(self):
        return f"{self.newsletter.title} -> {self.email}"


class NewsletterUnsubscribe(models.Model):
    """
    Trace les désabonnements pour analyse.
    """
    subscription = models.ForeignKey(NewsletterSubscription, on_delete=models.CASCADE, related_name='unsubscribe_logs')
    email = models.EmailField()
    reason = models.TextField(blank=True, verbose_name='Raison')
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='Désabonné le')
    
    class Meta:
        verbose_name = 'Désabonnement'
        verbose_name_plural = 'Désabonnements'
        ordering = ['-created_at']
    
    def __str__(self):
        return f"{self.email} - {self.created_at.strftime('%d/%m/%Y')}"


class SiteSettings(models.Model):
    """
    Paramètres et statistiques du site web (modifiables depuis le dashboard)
    """
    # Statistiques affichées sur le site
    clients_count = models.IntegerField(default=500, verbose_name='Nombre de clients')
    projects_completed = models.IntegerField(default=50, verbose_name='Projets complétés')
    years_experience = models.IntegerField(default=5, verbose_name='Années d\'expérience')
    team_members_count = models.IntegerField(default=15, verbose_name='Membres de l\'équipe')
    services_count = models.IntegerField(default=10, verbose_name='Services offerts')
    
    # Informations de contact
    phone_number = models.CharField(max_length=100, blank=True, verbose_name='Téléphone')
    email_address = models.EmailField(blank=True, verbose_name='Email')
    address = models.TextField(blank=True, verbose_name='Adresse')
    
    # Heures d'ouverture
    working_hours = models.TextField(blank=True, default='Lundi - Vendredi: 8h00 - 17h00', verbose_name='Heures de travail')
    
    # Réseaux sociaux
    facebook_url = models.URLField(blank=True, verbose_name='Facebook')
    twitter_url = models.URLField(blank=True, verbose_name='Twitter')
    linkedin_url = models.URLField(blank=True, verbose_name='LinkedIn')
    instagram_url = models.URLField(blank=True, verbose_name='Instagram')
    youtube_url = models.URLField(blank=True, verbose_name='YouTube')
    github_url = models.URLField(blank=True, verbose_name='GitHub')
    
    # Newsletter et marketing
    newsletter_description = models.TextField(blank=True, verbose_name='Description newsletter')

    # Configuration email dynamique
    smtp_host = models.CharField(max_length=255, blank=True, verbose_name='Serveur SMTP')
    smtp_port = models.PositiveIntegerField(default=465, verbose_name='Port SMTP')
    smtp_username = models.CharField(max_length=255, blank=True, verbose_name='Utilisateur SMTP')
    smtp_password = models.CharField(max_length=512, blank=True, verbose_name='Mot de passe SMTP (chiffré)')
    smtp_use_tls = models.BooleanField(default=False, verbose_name='Utiliser TLS')
    smtp_use_ssl = models.BooleanField(default=True, verbose_name='Utiliser SSL')
    smtp_timeout = models.PositiveIntegerField(default=20, verbose_name='Timeout SMTP (secondes)')
    default_from_email = models.EmailField(blank=True, verbose_name='Email expéditeur par défaut')
    server_email = models.EmailField(blank=True, verbose_name='Email système')
    info_email = models.EmailField(blank=True, verbose_name='Email info')
    newsletter_email = models.EmailField(blank=True, verbose_name='Email newsletter')
    
    # SEO
    meta_description = models.TextField(blank=True, verbose_name='Meta description')
    meta_keywords = models.TextField(blank=True, verbose_name='Mots-clés SEO')
    
    # Gestion
    is_active = models.BooleanField(default=True, verbose_name='Actif')
    updated_at = models.DateTimeField(auto_now=True, verbose_name='Dernière mise à jour')
    updated_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, verbose_name='Modifié par')
    
    class Meta:
        verbose_name = 'Paramètres du site'
        verbose_name_plural = 'Paramètres du site'
    
    def __str__(self):
        return f"Paramètres du site (mis à jour le {self.updated_at.strftime('%d/%m/%Y')})"
    
    @classmethod
    def get_settings(cls):
        """Récupère les paramètres actifs ou crée des paramètres par défaut"""
        settings_obj = cls.objects.filter(is_active=True).first()
        if not settings_obj:
            settings_obj = cls.objects.create()
        return settings_obj

    # ----- SMTP password encryption helpers -----

    def set_smtp_password(self, plaintext: str):
        """Encrypt and store the SMTP password."""
        from core.utils.crypto import encrypt_secret
        encrypted = encrypt_secret(plaintext)
        if encrypted is not None:
            # Fernet tokens are URL-safe base64 — safe for CharField
            self.smtp_password = encrypted.decode() if isinstance(encrypted, bytes) else encrypted

    def get_smtp_password(self) -> str:
        """Return the decrypted SMTP password."""
        from core.utils.crypto import decrypt_secret
        if not self.smtp_password:
            return ''
        raw = self.smtp_password.encode() if isinstance(self.smtp_password, str) else self.smtp_password
        return decrypt_secret(raw)

    def save(self, *args, **kwargs):
        # If smtp_password looks like plaintext (no Fernet prefix), encrypt it
        if self.smtp_password and not self.smtp_password.startswith('gAAAAA'):
            self.set_smtp_password(self.smtp_password)
        super().save(*args, **kwargs)

    def sync_public_statistics(self, save=True):
        """Synchronise les compteurs publics avec les données réelles en base."""
        from clients.models import Client
        from services.models import Service
        from accounts.models import User

        self.clients_count = Client.objects.count()
        from projects.models import Project
        self.projects_completed = Project.objects.filter(status='completed').count()
        self.team_members_count = User.objects.filter(is_core_team=True, is_active=True).count()
        self.services_count = Service.objects.filter(is_active=True).count()

        if save:
            self.save(update_fields=['clients_count', 'projects_completed', 'team_members_count', 'services_count'])

        return self

    @property
    def address_fr(self):
        return self.address

    @property
    def address_en(self):
        return self.address

    @property
    def working_hours_fr(self):
        return self.working_hours

    @property
    def working_hours_en(self):
        return self.working_hours

    @property
    def newsletter_description_fr(self):
        return self.newsletter_description

    @property
    def newsletter_description_en(self):
        return self.newsletter_description

    @property
    def email_delivery_enabled(self):
        return bool(self.smtp_host and self.smtp_username and self.smtp_password)

    @property
    def meta_description_fr(self):
        return self.meta_description

    @property
    def meta_description_en(self):
        return self.meta_description


class Partner(models.Model):
    """
    Partenaires et clients qui font confiance à CGA
    """
    name = models.CharField(max_length=200, verbose_name='Nom du partenaire')
    logo = models.ImageField(upload_to='partners/', verbose_name='Logo')
    website_url = models.URLField(blank=True, verbose_name='Site web')
    description = models.TextField(blank=True, verbose_name='Description')
    order = models.IntegerField(default=0, verbose_name='Ordre d\'affichage')
    is_featured = models.BooleanField(default=True, verbose_name='Affiché sur le site')
    created_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        ordering = ['order', 'name']
        verbose_name = 'Partenaire'
        verbose_name_plural = 'Partenaires'
    
    def __str__(self):
        return self.name

    @property
    def description_fr(self):
        return self.description

    @property
    def description_en(self):
        return self.description


class Technology(models.Model):
    """
    Technologies maîtrisées par CGA: affichées sur la page d'accueil (section Technos)
    """
    CATEGORY_CHOICES = [
        ('language', 'Langage'),
        ('framework', 'Framework'),
        ('database', 'Base de données'),
        ('cloud', 'Cloud & DevOps'),
        ('mobile', 'Mobile'),
        ('tool', 'Outil'),
    ]

    name = models.CharField(max_length=100, verbose_name='Nom')
    icon_class = models.CharField(max_length=150, blank=True, verbose_name='Icône FontAwesome',
                                   help_text='Ex: fab fa-python, fab fa-react')
    logo_url = models.URLField(blank=True, verbose_name='URL du logo')
    category = models.CharField(max_length=30, choices=CATEGORY_CHOICES, default='tool', verbose_name='Catégorie')
    color = models.CharField(max_length=20, blank=True, verbose_name='Couleur', help_text='Code hex ex: #3776AB')
    order = models.IntegerField(default=0, verbose_name='Ordre d\'affichage')
    is_active = models.BooleanField(default=True, verbose_name='Actif')

    class Meta:
        ordering = ['category', 'order', 'name']
        verbose_name = 'Technologie'
        verbose_name_plural = 'Technologies'

    def __str__(self):
        return self.name


class PortfolioProject(models.Model):
    """
    Projets réalisés par CGA – visibles sur le site public (page Portfolio)
    """
    CATEGORY_CHOICES = [
        ('web', 'Web'),
        ('mobile', 'Mobile'),
        ('erp', 'ERP / CRM'),
        ('ai', 'IA & Data'),
        ('design', 'Design & Multimédia'),
        ('infra', 'Infrastructure & Réseaux'),
        ('other', 'Autre'),
    ]

    title = models.CharField(max_length=300, verbose_name='Titre')
    slug = models.SlugField(unique=True, verbose_name='Slug URL')
    category = models.CharField(max_length=20, choices=CATEGORY_CHOICES, verbose_name='Catégorie')
    description = models.TextField(verbose_name='Description')
    image = models.ImageField(upload_to='portfolio/', verbose_name='Image principale')
    client_name = models.CharField(max_length=200, blank=True, verbose_name='Nom du client')
    year = models.IntegerField(verbose_name='Année de réalisation')
    url = models.URLField(blank=True, verbose_name='Lien du projet')
    service = models.ForeignKey('services.Service', on_delete=models.SET_NULL, null=True, blank=True,
                                related_name='portfolio_projects', verbose_name='Service associé')
    technologies = models.ManyToManyField(Technology, blank=True, verbose_name='Technologies utilisées')
    team_members = models.ManyToManyField(settings.AUTH_USER_MODEL, blank=True,
                                          limit_choices_to={'is_core_team': True},
                                          related_name='portfolio_projects', verbose_name='Membres de l\'équipe')
    is_featured = models.BooleanField(default=False, verbose_name='Mis en avant')
    order = models.IntegerField(default=0, verbose_name='Ordre d\'affichage')
    is_active = models.BooleanField(default=True, verbose_name='Actif')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-is_featured', 'order', '-year']
        verbose_name = 'Projet Portfolio'
        verbose_name_plural = 'Projets Portfolio'

    def __str__(self):
        return self.title

    def get_category_display_fr(self):
        return dict(self.CATEGORY_CHOICES).get(self.category, self.category)

    @property
    def title_fr(self):
        return self.title

    @property
    def title_en(self):
        return self.title

    @property
    def description_fr(self):
        return self.description

    @property
    def description_en(self):
        return self.description


class LegalPage(models.Model):
    """
    Pages légales et statutaires (Mentions légales, CGU, Politique de confidentialité, Statuts, etc.)
    """
    PAGE_TYPE_CHOICES = [
        ('legal', 'Mentions légales'),
        ('terms', 'Conditions générales d\'utilisation'),
        ('privacy', 'Politique de confidentialité'),
        ('statuts', 'Statuts de la société'),
        ('other', 'Autre'),
    ]
    
    title = models.CharField(max_length=300, verbose_name='Titre')
    slug = models.SlugField(unique=True, verbose_name='Slug URL')
    page_type = models.CharField(max_length=20, choices=PAGE_TYPE_CHOICES, default='other', verbose_name='Type de page')
    
    # Contenu principal
    content = models.TextField(verbose_name='Contenu', help_text='Supporte le HTML')
    
    # Informations société (pour page mentions légales)
    company_name = models.CharField(max_length=300, blank=True, verbose_name='Raison sociale')
    company_form = models.CharField(max_length=100, blank=True, verbose_name='Forme juridique')
    registration_number = models.CharField(max_length=200, blank=True, verbose_name='Numéro d\'enregistrement')
    headquarters_address = models.TextField(blank=True, verbose_name='Siège social')
    share_capital = models.CharField(max_length=200, blank=True, verbose_name='Capital social')
    legal_representative = models.CharField(max_length=200, blank=True, verbose_name='Représentant légal')
    
    # Meta
    is_active = models.BooleanField(default=True, verbose_name='Active')
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='Créé le')
    updated_at = models.DateTimeField(auto_now=True, verbose_name='Mis à jour le')
    updated_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, verbose_name='Modifié par')
    
    class Meta:
        ordering = ['page_type', 'title']
        verbose_name = 'Page légale'
        verbose_name_plural = 'Pages légales'
    
    def __str__(self):
        return f"{self.get_page_type_display()} - {self.title}"

    @property
    def title_fr(self):
        return self.title

    @property
    def title_en(self):
        return self.title

    @property
    def content_fr(self):
        return self.content

    @property
    def content_en(self):
        return self.content


class Feedback(models.Model):
    """
    Retours et avis des clients/visiteurs
    - Système d'évaluation par étoiles (1-5)
    - Visible publiquement (si approuvé)
    """
    STATUS_CHOICES = [
        ('pending', 'En attente'),
        ('approved', 'Approuvé'),
        ('rejected', 'Rejeté'),
    ]
    
    # Informations client
    name = models.CharField(max_length=200, verbose_name='Nom')
    email = models.EmailField(verbose_name='Email')
    
    # Feedback
    subject = models.CharField(max_length=300, verbose_name='Sujet')
    message = models.TextField(verbose_name='Votre avis')
    rating = models.IntegerField(
        default=5,
        choices=[(i, f'{i} {chr(9733)}' if i == 1 else f'{i} {chr(9733)*i}') for i in range(1, 6)],
        verbose_name='Note'
    )
    
    # Optionnel: Service ou projet concerné
    service = models.ForeignKey(
        'services.Service',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='feedbacks',
        verbose_name='Service concerné'
    )
    
    # Gestion
    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default='pending',
        verbose_name='Statut'
    )
    is_featured = models.BooleanField(default=False, verbose_name='Mis en avant')
    approval_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='approved_feedbacks',
        verbose_name='Approuvé par'
    )
    rejection_reason = models.TextField(blank=True, verbose_name='Raison du rejet')
    
    # Dates
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='Créé le')
    approved_at = models.DateTimeField(null=True, blank=True, verbose_name='Approuvé le')
    
    class Meta:
        ordering = ['-is_featured', '-created_at']
        verbose_name = 'Feedback'
        verbose_name_plural = 'Feedbacks'
        indexes = [
            models.Index(fields=['status', '-created_at']),
            models.Index(fields=['-is_featured', 'status']),
        ]
    
    def __str__(self):
        return f"{self.name} - {self.subject} ({self.get_rating_display()})"
    
    def get_rating_display(self):
        return '⭐' * self.rating
    
    def approve(self, approved_by):
        """Approuver le feedback"""
        self.status = 'approved'
        self.approval_by = approved_by
        self.approved_at = models.functions.Now()
        self.save(update_fields=['status', 'approval_by', 'approved_at'])
    
    def reject(self, reason=''):
        """Rejeter le feedback"""
        self.status = 'rejected'
        self.rejection_reason = reason
        self.save(update_fields=['status', 'rejection_reason'])
    
    def get_absolute_url(self):
        from django.urls import reverse
        return reverse('website:feedback_detail', kwargs={'pk': self.pk})


class JobListing(models.Model):
    """
    Modèle unifié pour toutes les annonces: emplois et stages.
    Un stage est une annonce avec category='internship'.
    """
    class Category(models.TextChoices):
        INTERNSHIP = 'internship', 'Stage'
        FULL_TIME = 'full_time', 'Temps plein'
        PART_TIME = 'part_time', 'Temps partiel'

    CATEGORY_CHOICES = Category.choices

    WORK_MODE_CHOICES = [
        ('remote', 'À distance'),
        ('hybrid', 'Hybride'),
        ('onsite', 'Présentiel'),
    ]

    STATUS_CHOICES = [
        ('draft', 'Brouillon'),
        ('published', 'Publiée'),
        ('closed', 'Fermée'),
        ('archived', 'Archivée'),
    ]

    EXPERIENCE_LEVEL_CHOICES = [
        ('student', 'Étudiant'),
        ('junior', 'Junior'),
        ('mid', 'Intermédiaire'),
        ('senior', 'Senior'),
        ('all', 'Tous niveaux'),
    ]

    # Informations générales
    title = models.CharField(max_length=300, verbose_name='Titre du poste')
    slug = models.SlugField(unique=True, verbose_name='URL')
    description = models.TextField(verbose_name='Description complète')
    short_description = models.CharField(max_length=500, blank=True, verbose_name='Description courte')

    # Catégorie: un stage est une annonce avec category='internship'
    category = models.CharField(max_length=20, choices=Category.choices, default=Category.FULL_TIME, verbose_name='Catégorie')
    department = models.ForeignKey(
        'internships.Department', on_delete=models.SET_NULL,
        null=True, blank=True, related_name='job_listings', verbose_name='Département',
    )
    cover_image = models.ImageField(upload_to='internships/covers/', blank=True, null=True, verbose_name='Image')
    duration = models.CharField(max_length=100, blank=True, verbose_name='Durée')
    work_mode = models.CharField(max_length=20, choices=WORK_MODE_CHOICES, default='hybrid', verbose_name='Mode de travail')
    available_positions = models.PositiveIntegerField(default=1, verbose_name='Places disponibles')

    # Détails du poste
    experience_level = models.CharField(max_length=20, choices=EXPERIENCE_LEVEL_CHOICES, default='junior', verbose_name='Niveau requis')
    responsibilities = models.TextField(blank=True, verbose_name='Responsabilités')
    requirements = models.TextField(blank=True, verbose_name='Prérequis')
    tags = models.CharField(max_length=300, blank=True, verbose_name='Tags')
    required_skills = models.TextField(help_text='Séparer les compétences par des virgules', verbose_name='Compétences requises')
    
    # Contexte
    service_pole = models.CharField(max_length=100, blank=True, verbose_name='Pôle/Département')
    team_size = models.CharField(max_length=100, blank=True, verbose_name='Taille de l\'équipe')
    reporting_to = models.CharField(max_length=200, blank=True, verbose_name='Rattachement')
    
    # Salaire et avantages
    salary_min = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True, verbose_name='Salaire min (USD)')
    salary_max = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True, verbose_name='Salaire max (USD)')
    salary_currency = models.CharField(max_length=3, default='USD', verbose_name='Devise')
    benefits = models.TextField(blank=True, help_text='Avantages offerts', verbose_name='Avantages')
    
    # Questions personnalisées
    questions = JSONField(default=dict, blank=True, verbose_name='Questions personnalisées', help_text='Format: {"questions": [{"id": "q1", "text": "...", "type": "text|textarea|choice|multiple_choice", "required": true, "options": [...]}]}')
    
    # Localisation
    location = models.CharField(max_length=200, verbose_name='Localisation')
    is_remote = models.BooleanField(default=False, verbose_name='Télétravail possible')
    
    # Gestion
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='draft', verbose_name='Statut')
    contact_email = models.EmailField(verbose_name='Email de contact')
    contact_person = models.CharField(max_length=200, blank=True, verbose_name='Personne de contact')
    
    # Statistiques
    application_count = models.IntegerField(default=0, verbose_name='Nombre de candidatures')
    
    # Dates
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='Créée le')
    updated_at = models.DateTimeField(auto_now=True, verbose_name='Mise à jour le')
    published_at = models.DateTimeField(null=True, blank=True, verbose_name='Publiée le')
    deadline = models.DateField(null=True, blank=True, verbose_name='Date limite de candidature')
    
    class Meta:
        ordering = ['-published_at', '-created_at']
        verbose_name = 'Offre d\'emploi'
        verbose_name_plural = 'Offres d\'emploi'
        indexes = [
            models.Index(fields=['status', '-published_at']),
            models.Index(fields=['slug']),
        ]
    
    def __str__(self):
        return f"{self.title} ({self.get_category_display()})"
    
    def save(self, *args, **kwargs):
        if not self.slug:
            from django.utils.text import slugify
            base_slug = slugify(self.title)
            self.slug = base_slug
            counter = 1
            while JobListing.objects.filter(slug=self.slug).exclude(pk=self.pk).exists():
                self.slug = f"{base_slug}-{counter}"
                counter += 1
        
        if self.status == 'published' and not self.published_at:
            self.published_at = timezone.now()
        
        super().save(*args, **kwargs)
    
    def get_absolute_url(self):
        from django.urls import reverse
        return reverse('website:job_detail', kwargs={'slug': self.slug})
    
    @property
    def is_open(self):
        from django.utils import timezone
        return (
            self.status == 'published' and
            (not self.deadline or self.deadline >= timezone.now().date())
        )

    @property
    def is_internship(self):
        return self.category == 'internship'
    
    @property
    def salary_display(self):
        if self.salary_min and self.salary_max:
            return f"{self.salary_min:,.0f} - {self.salary_max:,.0f} {self.salary_currency}"
        elif self.salary_min:
            return f"À partir de {self.salary_min:,.0f} {self.salary_currency}"
        elif self.salary_max:
            return f"Jusqu'à {self.salary_max:,.0f} {self.salary_currency}"
        return "À discuter"

    @property
    def required_skills_list(self):
        return [skill.strip() for skill in self.required_skills.split(',') if skill.strip()]

    @property
    def benefits_list(self):
        return [benefit.strip() for benefit in self.benefits.splitlines() if benefit.strip()]

    @property
    def tags_list(self):
        return [item.strip() for item in self.tags.split(',') if item.strip()]
