from django.db import models
from django.utils import timezone
from core.status import InvoiceStatus, HasStatusMixin
from core.notifications import emit_new_invoice_event


class Invoice(HasStatusMixin):
    """
    Factures
    Uses centralized InvoiceStatus from core.status module
    """
    
    # Reference to the central status enum
    STATUS_ENUM = InvoiceStatus
    
    invoice_number = models.CharField(max_length=50, unique=True, blank=True, null=True)
    client = models.ForeignKey('clients.Client', on_delete=models.CASCADE, related_name='invoices')
    project = models.ForeignKey('projects.Project', on_delete=models.SET_NULL, null=True, blank=True, related_name='invoices')
    
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    tax_rate = models.DecimalField(max_digits=5, decimal_places=2, default=0, help_text='Taux de TVA en %')
    
    issue_date = models.DateField(default=timezone.now)
    due_date = models.DateField()
    status = models.CharField(max_length=50, choices=InvoiceStatus.choices, default=InvoiceStatus.DRAFT)
    
    notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    created_by = models.ForeignKey('accounts.User', on_delete=models.SET_NULL, null=True)
    
    class Meta:
        verbose_name = 'Facture'
        verbose_name_plural = 'Factures'
        ordering = ['-issue_date']
    
    def __str__(self):
        return f"Facture {self.invoice_number} - {self.client.name}"
    
    @property
    def tax_amount(self):
        return (self.amount * self.tax_rate) / 100
    
    @property
    def total_amount(self):
        return self.amount + self.tax_amount
    
    @property
    def is_overdue(self):
        return self.status != InvoiceStatus.PAID and self.due_date < timezone.now().date()
    
    def save(self, *args, **kwargs):
        """Auto-generate invoice number and emit event when invoice is created"""
        from finance.numbering import generate_invoice_number
        
        # Auto-generate invoice number if not provided
        if not self.invoice_number:
            self.invoice_number = generate_invoice_number()
        
        is_new = self.pk is None
        super().save(*args, **kwargs)
        if is_new:
            emit_new_invoice_event(self)


class Payment(models.Model):
    """
    Paiements reçus
    """
    PAYMENT_METHOD = [
        ('cash', 'Espèces'),
        ('bank_transfer', 'Virement bancaire'),
        ('mobile_money', 'Mobile Money'),
        ('check', 'Chèque'),
        ('card', 'Carte bancaire'),
    ]
    
    client = models.ForeignKey('clients.Client', on_delete=models.CASCADE, related_name='payments')
    invoice = models.ForeignKey(Invoice, on_delete=models.SET_NULL, null=True, blank=True, related_name='payments')
    
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    payment_method = models.CharField(max_length=20, choices=PAYMENT_METHOD)
    payment_date = models.DateField(default=timezone.now)
    reference = models.CharField(max_length=100, blank=True, help_text='Numéro de référence')
    
    notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    recorded_by = models.ForeignKey('accounts.User', on_delete=models.SET_NULL, null=True)
    
    class Meta:
        verbose_name = 'Paiement'
        verbose_name_plural = 'Paiements'
        ordering = ['-payment_date']
    
    def __str__(self):
        return f"Paiement {self.amount} USD - {self.client.name}"


class Expense(models.Model):
    """
    Dépenses de l'entreprise
    """
    EXPENSE_CATEGORY = [
        ('salary', 'Salaires'),
        ('equipment', 'Équipement'),
        ('software', 'Logiciels'),
        ('rent', 'Loyer'),
        ('utilities', 'Services publics'),
        ('marketing', 'Marketing'),
        ('transport', 'Transport'),
        ('other', 'Autre'),
    ]
    
    category = models.CharField(max_length=50, choices=EXPENSE_CATEGORY)
    description = models.CharField(max_length=200)
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    expense_date = models.DateField(default=timezone.now)
    project = models.ForeignKey('projects.Project', on_delete=models.SET_NULL, null=True, blank=True, related_name='expenses')
    
    receipt = models.FileField(upload_to='receipts/', blank=True, null=True)
    notes = models.TextField(blank=True)
    
    created_at = models.DateTimeField(auto_now_add=True)
    recorded_by = models.ForeignKey('accounts.User', on_delete=models.SET_NULL, null=True)
    
    class Meta:
        verbose_name = 'Dépense'
        verbose_name_plural = 'Dépenses'
        ordering = ['-expense_date']
    
    def __str__(self):
        return f"{self.get_category_display()} - {self.amount} USD"


class FinancialReport(models.Model):
    """
    Rapports financiers mensuels
    """
    month = models.DateField()
    total_revenue = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    total_expenses = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    net_profit = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    
    report_file = models.FileField(upload_to='financial_reports/', blank=True, null=True)
    notes = models.TextField(blank=True)
    
    created_at = models.DateTimeField(auto_now_add=True)
    generated_by = models.ForeignKey('accounts.User', on_delete=models.SET_NULL, null=True)
    
    class Meta:
        verbose_name = 'Rapport Financier'
        verbose_name_plural = 'Rapports Financiers'
        ordering = ['-month']
        unique_together = ['month']
    
    def __str__(self):
        return f"Rapport {self.month.strftime('%B %Y')}"
