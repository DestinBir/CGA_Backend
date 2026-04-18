from django.db import models
from django.utils import timezone
from decimal import Decimal
from core.status import InvoiceStatus, HasStatusMixin
from core.notifications import emit_new_invoice_event


class Invoice(HasStatusMixin):
    """
    Factures avec gestion des lignes
    Uses centralized InvoiceStatus from core.status module
    """
    
    # Reference to the central status enum
    STATUS_ENUM = InvoiceStatus
    
    invoice_number = models.CharField(max_length=50, unique=True, blank=True, null=True)
    client = models.ForeignKey('clients.Client', on_delete=models.CASCADE, related_name='invoices')
    project = models.ForeignKey('projects.Project', on_delete=models.SET_NULL, null=True, blank=True, related_name='invoices')
    
    # Amount will be calculated from line items - kept for backward compatibility
    amount = models.DecimalField(max_digits=12, decimal_places=2, blank=True, null=True)
    tax_rate = models.DecimalField(max_digits=5, decimal_places=2, default=0, help_text='Taux de TVA en %')
    
    issue_date = models.DateField(default=timezone.now)
    due_date = models.DateField()
    status = models.CharField(max_length=50, choices=InvoiceStatus.choices, default=InvoiceStatus.DRAFT)
    
    # Tracking if sent to client
    sent_date = models.DateTimeField(null=True, blank=True, help_text='Date d\'envoi au client')
    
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
    def subtotal(self):
        """Calculate subtotal from line items"""
        return sum(line.total for line in self.line_items.all()) or self.amount or Decimal('0')
    
    @property
    def tax_amount(self):
        return (self.subtotal * self.tax_rate) / 100
    
    @property
    def total_amount(self):
        return self.subtotal + self.tax_amount
    
    @property
    def is_overdue(self):
        return self.status != InvoiceStatus.PAID and self.due_date < timezone.now().date()
    
    @property
    def is_sent(self):
        """Check if invoice has been sent to client"""
        return self.sent_date is not None
    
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


class InvoiceLineItem(models.Model):
    """
    Ligne de facturation avec libellé, quantité, unité et total
    """
    UNIT_CHOICES = [
        ('unit', 'Unité(s)'),
        ('hour', 'Heure(s)'),
        ('day', 'Jour(s)'),
        ('week', 'Semaine(s)'),
        ('month', 'Mois'),
        ('km', 'Kilomètre(s)'),
        ('liter', 'Litre(s)'),
        ('kg', 'Kilogramme(s)'),
        ('m2', 'Mètre(s) carré(s)'),
        ('m3', 'Mètre(s) cube(s)'),
    ]
    
    invoice = models.ForeignKey(Invoice, on_delete=models.CASCADE, related_name='line_items')
    
    # Line description
    libelle = models.CharField(max_length=255, verbose_name='Libellé/Description')
    description = models.TextField(blank=True, verbose_name='Description détaillée')
    
    # Quantity and unit
    quantity = models.DecimalField(max_digits=10, decimal_places=2, default=1)
    unit = models.CharField(max_length=20, choices=UNIT_CHOICES, default='unit')
    
    # Unit price and total
    unit_price = models.DecimalField(max_digits=12, decimal_places=2)
    
    # Discount (optional)
    discount_percent = models.DecimalField(max_digits=5, decimal_places=2, default=0, help_text='Remise en %')
    
    # Ordering
    order = models.PositiveIntegerField(default=0)
    
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        verbose_name = 'Ligne de Facture'
        verbose_name_plural = 'Lignes de Facture'
        ordering = ['order', 'created_at']
    
    def __str__(self):
        return f"{self.libelle} x {self.quantity}"
    
    @property
    def total(self):
        """Calculate line total with discount"""
        subtotal = self.quantity * self.unit_price
        discount = (subtotal * self.discount_percent) / 100
        return subtotal - discount


class ProformaLineItem(models.Model):
    """
    Ligne de proforma avec libellé, quantité, unité et total
    """
    UNIT_CHOICES = [
        ('unit', 'Unité(s)'),
        ('hour', 'Heure(s)'),
        ('day', 'Jour(s)'),
        ('week', 'Semaine(s)'),
        ('month', 'Mois'),
        ('km', 'Kilomètre(s)'),
        ('liter', 'Litre(s)'),
        ('kg', 'Kilogramme(s)'),
        ('m2', 'Mètre(s) carré(s)'),
        ('m3', 'Mètre(s) cube(s)'),
    ]
    
    proforma = models.ForeignKey('Proforma', on_delete=models.CASCADE, related_name='line_items')
    
    # Line description
    libelle = models.CharField(max_length=255, verbose_name='Libellé/Description')
    description = models.TextField(blank=True, verbose_name='Description détaillée')
    
    # Quantity and unit
    quantity = models.DecimalField(max_digits=10, decimal_places=2, default=1)
    unit = models.CharField(max_length=20, choices=UNIT_CHOICES, default='unit')
    
    # Unit price and total
    unit_price = models.DecimalField(max_digits=12, decimal_places=2)
    
    # Discount (optional)
    discount_percent = models.DecimalField(max_digits=5, decimal_places=2, default=0, help_text='Remise en %')
    
    # Ordering
    order = models.PositiveIntegerField(default=0)
    
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        verbose_name = 'Ligne de Proforma'
        verbose_name_plural = 'Lignes de Proforma'
        ordering = ['order', 'created_at']
    
    def __str__(self):
        return f"{self.libelle} x {self.quantity}"
    
    @property
    def total(self):
        """Calculate line total with discount"""
        subtotal = self.quantity * self.unit_price
        discount = (subtotal * self.discount_percent) / 100
        return subtotal - discount

