import secrets

from django.contrib.auth.models import AbstractUser
from django.db import models
from django.utils.text import slugify
from django.utils import timezone
from datetime import timedelta

class User(AbstractUser):
    """
    Modèle utilisateur personnalisé pour CGA
    """
    ROLE_CHOICES = [
        ('admin', 'Administrateur'),
        ('direction', 'Direction'),
        ('project_manager', 'Responsable Projet'),
        ('finance', 'Finance'),
        ('marketing', 'Marketing'),
        ('internship', 'Stagiaire'),
        ('employee', 'Employé'),
    ]
    
    role = models.CharField(max_length=20, choices=ROLE_CHOICES, default='employee')
    must_change_password = models.BooleanField(default=False, verbose_name='Doit changer son mot de passe')
    phone = models.CharField(max_length=20, blank=True)
    avatar = models.ImageField(upload_to='avatars/', blank=True, null=True)
    
    # Core Team Fields
    is_core_team = models.BooleanField(default=False, verbose_name='Membre de l\'équipe principale')
    slug = models.SlugField(unique=True, blank=True, verbose_name='Slug URL portfolio')
    position = models.CharField(max_length=200, blank=True, verbose_name='Poste')
    bio = models.TextField(blank=True, verbose_name='Biographie courte')
    portfolio_bio = models.TextField(blank=True, verbose_name='Biographie longue portfolio')
    skills = models.TextField(blank=True, verbose_name='Compétences',
                              help_text='Séparer par des virgules, ex: Python, Django, React')
    website_url = models.URLField(blank=True, verbose_name='Site web personnel')
    linkedin = models.URLField(blank=True, verbose_name='LinkedIn')
    twitter = models.URLField(blank=True, verbose_name='Twitter')
    github = models.URLField(blank=True, verbose_name='GitHub')
    instagram = models.URLField(blank=True, verbose_name='Instagram')
    facebook = models.URLField(blank=True, verbose_name='Facebook')
    display_order = models.IntegerField(default=0, verbose_name='Ordre d\'affichage')
    
    class Meta:
        verbose_name = 'Utilisateur'
        verbose_name_plural = 'Utilisateurs'
        ordering = ['-date_joined']
    
    def __str__(self):
        return f"{self.get_full_name() or self.username} ({self.get_role_display()})"

    def save(self, *args, **kwargs):
        if not self.slug:
            base = slugify(self.get_full_name() or self.username) or slugify(self.username) or 'user'
            self.slug = base
            counter = 1
            while User.objects.filter(slug=self.slug).exclude(pk=self.pk).exists():
                self.slug = f"{base}-{counter}"
                counter += 1
        super().save(*args, **kwargs)

    def get_skills_list(self):
        """Retourne les compétences sous forme de liste"""
        if self.skills:
            return [s.strip() for s in self.skills.split(',') if s.strip()]
        return []

    def get_avatar_url(self):
        """Retourne l'URL de l'avatar ou une image par défaut"""
        if self.avatar:
            return self.avatar.url
        return '/static/images/default_avatar.png'

    def allows(self, codename, obj=None):
        """Resolve a permission: role grants, individual grants and denials."""
        from apps.access.services import can
        return can(self, codename, obj)

    @property
    def can_manage_internships(self):
        return self.allows('internships.manage_internships')

    @property
    def is_admin_or_direction(self):
        return self.role in ['admin', 'direction']
    
    @property
    def can_manage_projects(self):
        return self.allows('projects.manage_projects')
    
    @property
    def can_manage_startups(self):
        return self.allows('startups.manage_startups')

    @property
    def can_manage_finance(self):
        return self.allows('finance.manage_finance')

    @property
    def can_manage_crm(self):
        return self.allows('crm.manage_crm')

    @property
    def can_manage_services(self):
        return self.allows('services.manage_services')

    @property
    def can_manage_content(self):
        return self.allows('content.manage_content')

    @property
    def can_manage_users(self):
        return self.allows('access.manage_users')

    @property
    def can_access_internship_portal(self):
        return self.role == 'internship'

    @property
    def can_manage_settings(self):
        return self.allows('settings.manage_settings')

    @property
    def can_manage_ai(self):
        return self.allows('content.manage_ai')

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

    @property
    def portfolio_bio_fr(self):
        return self.portfolio_bio

    @property
    def portfolio_bio_en(self):
        return self.portfolio_bio


class PasswordResetCode(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='reset_codes')
    code = models.CharField(max_length=64, unique=True)
    created_at = models.DateTimeField(auto_now_add=True)
    expires_at = models.DateTimeField()
    is_used = models.BooleanField(default=False)

    class Meta:
        verbose_name = 'Code de réinitialisation'
        verbose_name_plural = 'Codes de réinitialisation'

    def __str__(self):
        return f"{self.user.username} - {self.created_at:%d/%m/%Y %H:%M}"

    def save(self, *args, **kwargs):
        if not self.code:
            self.code = secrets.token_urlsafe(32)
        if not self.expires_at:
            self.expires_at = timezone.now() + timedelta(minutes=15)
        super().save(*args, **kwargs)

    @property
    def is_valid(self):
        return not self.is_used and self.expires_at > timezone.now()

