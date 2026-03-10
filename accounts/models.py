from django.contrib.auth.models import AbstractUser
from django.db import models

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
        ('employee', 'Employé'),
    ]
    
    role = models.CharField(max_length=20, choices=ROLE_CHOICES, default='employee')
    phone = models.CharField(max_length=20, blank=True)
    avatar = models.ImageField(upload_to='avatars/', blank=True, null=True)
    
    # Core Team Fields
    is_core_team = models.BooleanField(default=False, verbose_name='Membre de l\'équipe principale')
    position_fr = models.CharField(max_length=200, blank=True, verbose_name='Poste (FR)')
    position_en = models.CharField(max_length=200, blank=True, verbose_name='Poste (EN)')
    bio_fr = models.TextField(blank=True, verbose_name='Biographie (FR)')
    bio_en = models.TextField(blank=True, verbose_name='Biographie (EN)')
    linkedin = models.URLField(blank=True, verbose_name='LinkedIn')
    twitter = models.URLField(blank=True, verbose_name='Twitter')
    github = models.URLField(blank=True, verbose_name='GitHub')
    instagram = models.URLField(blank=True, verbose_name='Instagram')
    facebook = models.URLField(blank=True, verbose_name='Facebook')
    display_order = models.IntegerField(default=0, verbose_name='Ordre d\'affichage')
    
    date_joined = models.DateTimeField(auto_now_add=True)
    last_login = models.DateTimeField(auto_now=True)
    
    class Meta:
        verbose_name = 'Utilisateur'
        verbose_name_plural = 'Utilisateurs'
        ordering = ['-date_joined']
    
    def __str__(self):
        return f"{self.get_full_name() or self.username} ({self.get_role_display()})"
    
    @property
    def is_admin_or_direction(self):
        return self.role in ['admin', 'direction']
    
    @property
    def can_manage_projects(self):
        return self.role in ['admin', 'direction', 'project_manager']
    
    @property
    def can_manage_finance(self):
        return self.role in ['admin', 'direction', 'finance']
