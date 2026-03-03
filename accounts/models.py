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
