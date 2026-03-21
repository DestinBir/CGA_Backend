from django.db import models
from decimal import Decimal
from core.status import ProjectStatus, HasStatusMixin
from core.notifications import emit_new_project_event

class Project(HasStatusMixin):
    """
    Modèle pour gérer les projets CGA
    Uses centralized ProjectStatus from core.status module
    """
    
    # Reference to the central status enum
    STATUS_ENUM = ProjectStatus
    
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
    
    # status is inherited from HasStatusMixin, but we need to redefine it with choices
    status = models.CharField(max_length=50, choices=ProjectStatus.choices, default=ProjectStatus.DRAFT)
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
        verbose_name = 'Projet'
        verbose_name_plural = 'Projets'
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
        return self.status != ProjectStatus.COMPLETED and self.deadline < timezone.now().date()
    
    @property
    def is_over_budget(self):
        return self.total_expenses > self.budget
    
    def save(self, *args, **kwargs):
        """Emit event when project is created"""
        is_new = self.pk is None
        super().save(*args, **kwargs)
        if is_new:
            emit_new_project_event(self)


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
