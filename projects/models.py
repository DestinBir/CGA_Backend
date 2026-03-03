from django.db import models
from django.utils.translation import gettext_lazy as _
from decimal import Decimal

class Project(models.Model):
    """
    Modèle pour gérer les projets CGA
    """
    STATUS_CHOICES = [
        ('planning', 'Planification'),
        ('in_progress', 'En cours'),
        ('completed', 'Terminé'),
        ('on_hold', 'En pause'),
        ('cancelled', 'Annulé'),
    ]
    
    PRIORITY_CHOICES = [
        ('low', 'Basse'),
        ('medium', 'Moyenne'),
        ('high', 'Haute'),
        ('critical', 'Critique'),
    ]
    
    name = models.CharField(max_length=200, verbose_name='Nom du projet')
    client = models.ForeignKey('clients.Client', on_delete=models.CASCADE, related_name='projects')
    service = models.ForeignKey('services.Service', on_delete=models.SET_NULL, null=True, related_name='projects')
    description = models.TextField(verbose_name='Description')
    
    budget = models.DecimalField(max_digits=12, decimal_places=2, verbose_name='Budget')
    total_expenses = models.DecimalField(max_digits=12, decimal_places=2, default=0, verbose_name='Dépenses')
    
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='planning')
    priority = models.CharField(max_length=20, choices=PRIORITY_CHOICES, default='medium')
    
    start_date = models.DateField(verbose_name='Date de début')
    deadline = models.DateField(verbose_name='Date limite')
    completion_date = models.DateField(null=True, blank=True, verbose_name='Date de fin')
    
    project_manager = models.ForeignKey('accounts.User', on_delete=models.SET_NULL, null=True, related_name='managed_projects')
    team_members = models.ManyToManyField('accounts.User', blank=True, related_name='team_projects')
    
    notes = models.TextField(blank=True, verbose_name='Notes')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        verbose_name = _('Projet')
        verbose_name_plural = _('Projets')
        ordering = ['-created_at']
    
    def __str__(self):
        return f"{self.name} - {self.client.name}"
    
    @property
    def profit(self):
        return self.budget - self.total_expenses
    
    @property
    def profit_margin(self):
        if self.budget > 0:
            return (self.profit / self.budget) * 100
        return 0
    
    @property
    def is_overdue(self):
        from django.utils import timezone
        return self.status != 'completed' and self.deadline < timezone.now().date()
    
    @property
    def is_over_budget(self):
        return self.total_expenses > self.budget


class ProjectMilestone(models.Model):
    """
    Étapes importantes d'un projet
    """
    project = models.ForeignKey(Project, on_delete=models.CASCADE, related_name='milestones')
    title = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    due_date = models.DateField()
    completed = models.BooleanField(default=False)
    completed_date = models.DateField(null=True, blank=True)
    
    class Meta:
        ordering = ['due_date']
    
    def __str__(self):
        return f"{self.project.name} - {self.title}"


class ProjectDocument(models.Model):
    """
    Documents liés aux projets
    """
    project = models.ForeignKey(Project, on_delete=models.CASCADE, related_name='documents')
    title = models.CharField(max_length=200)
    document = models.FileField(upload_to='project_documents/')
    uploaded_at = models.DateTimeField(auto_now_add=True)
    uploaded_by = models.ForeignKey('accounts.User', on_delete=models.SET_NULL, null=True)
    
    def __str__(self):
        return f"{self.project.name} - {self.title}"
