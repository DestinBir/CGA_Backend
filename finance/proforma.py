"""
Proforma Invoice Model for Finance Module
Proformas are preliminary invoices sent before delivery
"""

from datetime import timedelta
from django.db import models
from django.utils import timezone
from core.status import InvoiceStatus, HasStatusMixin


class Proforma(HasStatusMixin):
    """
    Factures pro-forma avec gestion des lignes
    Preliminary invoices sent before project delivery
    """
    
    # Reference to the central status enum
    STATUS_ENUM = InvoiceStatus
    
    proforma_number = models.CharField(max_length=50, unique=True, db_index=True, blank=True, null=True)
    client = models.ForeignKey('clients.Client', on_delete=models.CASCADE, related_name='proformas')
    project = models.ForeignKey('projects.Project', on_delete=models.SET_NULL, null=True, blank=True, related_name='proformas')
    
    # Financial details - kept for backward compatibility
    amount = models.DecimalField(max_digits=12, decimal_places=2, blank=True, null=True, help_text='Montant HT')
    tax_rate = models.DecimalField(max_digits=5, decimal_places=2, default=0, help_text='Taux de TVA en %')
    currency = models.CharField(max_length=3, default='USD', help_text='Devise (USD, EUR, etc)')
    
    # Dates
    issue_date = models.DateField(default=timezone.now)
    expiry_date = models.DateField(help_text='Date d\'expiration du proforma')
    status = models.CharField(max_length=50, choices=InvoiceStatus.choices, default=InvoiceStatus.DRAFT)
    
    # Conversion to invoice
    converted_to_invoice = models.OneToOneField(
        'Invoice',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='source_proforma'
    )
    
    # Details
    description = models.TextField(blank=True, help_text='Description du travail/service')
    notes = models.TextField(blank=True, help_text='Conditions générales, notes particulières')
    pdf_file = models.FileField(upload_to='documents/proformas/', blank=True, null=True)
    
    # Tracking
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    created_by = models.ForeignKey('accounts.User', on_delete=models.SET_NULL, null=True)
    sent_date = models.DateTimeField(null=True, blank=True, help_text='Date d\'envoi au client')
    
    class Meta:
        verbose_name = 'Proforma'
        verbose_name_plural = 'Proformas'
        ordering = ['-issue_date']
        indexes = [
            models.Index(fields=['-issue_date']),
            models.Index(fields=['status', '-issue_date']),
        ]
    
    def __str__(self):
        return f"Proforma {self.proforma_number} - {self.client.name}"
    
    @property
    def subtotal(self):
        """Calculate subtotal from line items"""
        from decimal import Decimal
        return sum(line.total for line in self.line_items.all()) or self.amount or Decimal('0')
    
    @property
    def tax_amount(self):
        """Calculate tax amount"""
        return (self.subtotal * self.tax_rate) / 100
    
    @property
    def total_amount(self):
        """Calculate total amount including tax"""
        return self.subtotal + self.tax_amount
    
    @property
    def is_expired(self):
        """Check if proforma has expired"""
        return self.expiry_date < timezone.now().date() and not self.converted_to_invoice
    
    @property
    def is_overdue(self):
        """Check if proforma is past expiry date"""
        return timezone.now().date() > self.expiry_date
    
    @property
    def is_sent(self):
        """Check if proforma has been sent to client"""
        return self.sent_date is not None
    
    def save(self, *args, **kwargs):
        """Auto-generate proforma number on creation"""
        from finance.numbering import generate_proforma_number
        
        # Auto-generate proforma number if not provided
        if not self.proforma_number:
            self.proforma_number = generate_proforma_number()
        
        super().save(*args, **kwargs)
    
    def convert_to_invoice(self, user=None):
        """
        Convert this proforma to an actual invoice.
        Returns the created Invoice instance and copies line items.
        """
        from .models import Invoice, InvoiceLineItem
        from .numbering import generate_invoice_number
        
        if self.converted_to_invoice:
            return self.converted_to_invoice
        
        # Generate invoice number
        invoice_number = generate_invoice_number()
        
        # Create invoice from proforma
        invoice = Invoice.objects.create(
            invoice_number=invoice_number,
            client=self.client,
            project=self.project,
            amount=self.amount,
            tax_rate=self.tax_rate,
            issue_date=timezone.now().date(),
            due_date=timezone.now().date() + timedelta(days=30),
            status=InvoiceStatus.SENT,
            notes=f'Converted from Proforma {self.proforma_number}\n\n{self.notes}',
            created_by=user or self.created_by,
        )
        
        # Copy line items from proforma to invoice
        from .models import ProformaLineItem
        proforma_lines = ProformaLineItem.objects.filter(proforma=self)
        for pline in proforma_lines:
            InvoiceLineItem.objects.create(
                invoice=invoice,
                libelle=pline.libelle,
                description=pline.description,
                quantity=pline.quantity,
                unit=pline.unit,
                unit_price=pline.unit_price,
                discount_percent=pline.discount_percent,
                order=pline.order,
            )
        
        # Link proforma to invoice
        self.converted_to_invoice = invoice
        self.status = InvoiceStatus.SENT
        self.save(update_fields=['converted_to_invoice', 'status', 'updated_at'])
        
        return invoice
    
    def mark_as_sent(self, save=True):
        """Mark proforma as sent to client"""
        self.sent_date = timezone.now()
        self.status = InvoiceStatus.SENT
        if save:
            self.save(update_fields=['sent_date', 'status', 'updated_at'])
    
    def mark_as_rejected(self, save=True):
        """Mark proforma as rejected by client"""
        self.status = InvoiceStatus.CANCELLED
        if save:
            self.save(update_fields=['status', 'updated_at'])


# Update Invoice model to add proforma link
class InvoiceProformaLink(models.Model):
    """
    Tracks the relationship between invoices and proformas
    """
    proforma = models.OneToOneField(Proforma, on_delete=models.CASCADE, related_name='invoice_link')
    invoice = models.OneToOneField('Invoice', on_delete=models.CASCADE, related_name='proforma_link')
    conversion_date = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        verbose_name = 'Proforma-Invoice Link'
        verbose_name_plural = 'Proforma-Invoice Links'
    
    def __str__(self):
        return f"{self.proforma.proforma_number} → {self.invoice.invoice_number}"
