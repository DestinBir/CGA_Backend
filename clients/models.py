from django.db import models
from core.notifications import emit_new_client_event
from website.models import NewsletterSubscription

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
    
    name = models.CharField(max_length=200, verbose_name='Nom')
    client_type = models.CharField(max_length=20, choices=CLIENT_TYPE, default='company')
    email = models.EmailField()
    phone = models.CharField(max_length=20)
    address = models.TextField(blank=True)
    city = models.CharField(max_length=100, default='Bukavu')
    country = models.CharField(max_length=100, default='RDC')
    website = models.URLField(blank=True)
    
    contact_person = models.CharField(max_length=200, verbose_name='Personne de contact')
    contact_position = models.CharField(max_length=100, blank=True, verbose_name='Fonction')
    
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
        """Solde impayé"""
        total_invoiced = sum(invoice.amount for invoice in self.invoices.all())
        total_paid = sum(payment.amount for payment in self.payments.all())
        return total_invoiced - total_paid
    
    def save(self, *args, **kwargs):
        """Emit event when client is created"""
        is_new = self.pk is None
        super().save(*args, **kwargs)
        NewsletterSubscription.subscribe(
            email=self.email,
            name=self.contact_person or self.name,
            phone=self.phone,
            source='client_record',
        )
        if is_new:
            emit_new_client_event(self)


class ClientDocument(models.Model):
    """
    Documents liés aux clients (contrats, factures, etc.)
    """
    client = models.ForeignKey(Client, on_delete=models.CASCADE, related_name='documents')
    title = models.CharField(max_length=200)
    document = models.FileField(upload_to='client_documents/')
    uploaded_at = models.DateTimeField(auto_now_add=True)
    uploaded_by = models.ForeignKey('accounts.User', on_delete=models.SET_NULL, null=True)
    
    def __str__(self):
        return f"{self.client.name} - {self.title}"
