from django.db import models
from django.core.validators import FileExtensionValidator
from decimal import Decimal
from apps.core.status import InvoiceStatus
from apps.core.notifications import emit_new_client_event
from apps.core.utils.validators import validate_document_size
from apps.website.models import NewsletterSubscription

class Client(models.Model):
    """
    Modèle pour gérer les clients de CGA
    """
    CLIENT_STATUS = [
        ('prospect', 'Prospect'),
        ('active', 'Actif'),
        ('inactive', 'Inactif'),
        ('archive', 'Archivé'),
    ]
    
    CLIENT_TYPE = [
        ('individual', 'Particulier'),
        ('company', 'Entreprise'),
        ('ngo', 'ONG'),
        ('government', 'Institution Publique'),
    ]

    SOURCE_CHOICES = [
        ('website', 'Site web'),
        ('referral', 'Recommandation'),
        ('social_media', 'Réseaux sociaux'),
        ('event', 'Événement'),
        ('direct', 'Contact direct'),
        ('other', 'Autre'),
    ]

    INDUSTRY_CHOICES = [
        ('technology', 'Technologie'),
        ('education', 'Éducation'),
        ('healthcare', 'Santé'),
        ('finance', 'Finance'),
        ('commerce', 'Commerce'),
        ('government', 'Institution publique'),
        ('ngo', 'ONG'),
        ('other', 'Autre'),
    ]
    
    customer_code = models.CharField(max_length=30, unique=True, blank=True)
    name = models.CharField(max_length=200, verbose_name='Nom')
    client_type = models.CharField(max_length=20, choices=CLIENT_TYPE, default='company')
    industry = models.CharField(max_length=30, choices=INDUSTRY_CHOICES, default='other')
    source = models.CharField(max_length=30, choices=SOURCE_CHOICES, default='direct')
    tax_identification_number = models.CharField(max_length=100, blank=True, verbose_name='Numéro fiscal')
    email = models.EmailField()
    phone = models.CharField(max_length=20)
    address = models.TextField(blank=True)
    city = models.CharField(max_length=100, default='Bukavu')
    country = models.CharField(max_length=100, default='RDC')
    website = models.URLField(blank=True)
    
    contact_person = models.CharField(max_length=200, verbose_name='Personne de contact')
    contact_position = models.CharField(max_length=100, blank=True, verbose_name='Fonction')
    assigned_to = models.ForeignKey(
        'accounts.User',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='supervised_clients',
        limit_choices_to={'is_core_team': True},
        verbose_name='Assigné à',
    )
    
    status = models.CharField(max_length=20, choices=CLIENT_STATUS, default='prospect')
    notes = models.TextField(blank=True, verbose_name='Notes internes')
    
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    created_by = models.ForeignKey('accounts.User', on_delete=models.SET_NULL, null=True, related_name='created_clients')
    
    class Meta:
        verbose_name = 'Client'
        verbose_name_plural = 'Clients'
        ordering = ['-created_at']
    
    def __str__(self):
        return self.name
    
    @property
    def total_projects(self):
        return self.projects.count()
    
    @property
    def total_revenue(self):
        return sum(project.budget for project in self.projects.all())
    
    @property
    def outstanding_balance(self):
        """Solde des factures émises, après leurs paiements affectés."""
        invoices = self.invoices.filter(
            status__in=[InvoiceStatus.SENT, InvoiceStatus.PARTIALLY_PAID, InvoiceStatus.OVERDUE]
        ).prefetch_related('line_items', 'payments')
        return sum((invoice.outstanding_amount for invoice in invoices), Decimal('0'))
    
    def save(self, *args, **kwargs):
        """Emit event when client is created"""
        is_new = self.pk is None
        if not self.customer_code:
            self.customer_code = self.generate_customer_code()
        super().save(*args, **kwargs)
        NewsletterSubscription.subscribe(
            email=self.email,
            name=self.contact_person or self.name,
            phone=self.phone,
            source='client_record',
        )
        if is_new:
            emit_new_client_event(self)

    @classmethod
    def generate_customer_code(cls):
        prefix = 'CGA-CUS'
        count = cls.objects.filter(customer_code__startswith=prefix).count() + 1
        customer_code = f'{prefix}-{count:05d}'
        while cls.objects.filter(customer_code=customer_code).exists():
            count += 1
            customer_code = f'{prefix}-{count:05d}'
        return customer_code


class ClientDocument(models.Model):
    """
    Documents liés aux clients (contrats, factures, etc.)
    """
    client = models.ForeignKey(Client, on_delete=models.CASCADE, related_name='documents')
    title = models.CharField(max_length=200)
    document = models.FileField(
        upload_to='client_documents/',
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
        return f"{self.client.name} - {self.title}"
