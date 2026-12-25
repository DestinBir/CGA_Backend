from django.db import models
from django.core.validators import FileExtensionValidator
from decimal import Decimal
from apps.core.status import ProjectStatus, HasStatusMixin
from apps.core.notifications import emit_new_project_event
from apps.core.utils.validators import validate_document_size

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

    BILLING_MODEL_CHOICES = [
        ('fixed_price', 'Forfait'),
        ('time_materials', 'Temps passé'),
        ('retainer', 'Abonnement'),
        ('internal', 'Interne'),
    ]
    
    project_code = models.CharField(max_length=30, unique=True, blank=True)
    name = models.CharField(max_length=200, verbose_name='Nom du projet')
    client = models.ForeignKey('clients.Client', on_delete=models.PROTECT, related_name='projects')
    service = models.ForeignKey('services.Service', on_delete=models.SET_NULL, null=True, related_name='projects')
    description = models.TextField(verbose_name='Description')
    
    budget = models.DecimalField(max_digits=12, decimal_places=2, verbose_name='Budget')
    currency = models.CharField(max_length=3, default='USD')
    billing_model = models.CharField(max_length=30, choices=BILLING_MODEL_CHOICES, default='fixed_price')
    contract_reference = models.CharField(max_length=100, blank=True, verbose_name='Référence contrat')
    total_expenses = models.DecimalField(max_digits=12, decimal_places=2, default=0, verbose_name='Dépenses')
    progress_percent = models.PositiveSmallIntegerField(default=0, verbose_name='Progression (%)')
    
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

    @property
    def remaining_budget(self):
        return self.budget - self.total_expenses
    
    def save(self, *args, **kwargs):
        """Emit event when project is created"""
        is_new = self.pk is None
        if not self.project_code:
            self.project_code = self.generate_project_code()
        self.progress_percent = min(max(self.progress_percent or 0, 0), 100)
        super().save(*args, **kwargs)
        if is_new:
            emit_new_project_event(self)

    @classmethod
    def generate_project_code(cls):
        prefix = 'CGA-PRJ'
        count = cls.objects.filter(project_code__startswith=prefix).count() + 1
        project_code = f'{prefix}-{count:05d}'
        while cls.objects.filter(project_code=project_code).exists():
            count += 1
            project_code = f'{prefix}-{count:05d}'
        return project_code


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
    document = models.FileField(
        upload_to='project_documents/',
        validators=[
            FileExtensionValidator(allowed_extensions=[
                'pdf', 'doc', 'docx', 'xls', 'xlsx', 'ppt', 'pptx',
                'txt', 'csv', 'odt', 'ods', 'odp', 'jpg', 'jpeg', 'png',
            ]),
            validate_document_size,
        ],
    )
    uploaded_at = models.DateTimeField(auto_now_add=True)
    uploaded_by = models.ForeignKey('accounts.User', on_delete=models.SET_NULL, null=True)
    
    def __str__(self):
        return f"{self.project.name} - {self.title}"
