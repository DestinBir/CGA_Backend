from django.db import models
from django import VERSION as DJANGO_VERSION
from django.core.validators import FileExtensionValidator, MinValueValidator, MaxValueValidator
from django.utils import timezone
from decimal import Decimal
from datetime import timedelta
from apps.core.status import InvoiceStatus, HasStatusMixin
from apps.core.notifications import emit_new_invoice_event
from apps.core.utils.validators import validate_document_size
from .ohada import (
    ACCOUNTING_STANDARD,
    EXPENSE_CATEGORY_ACCOUNT_CODES,
    OHADA_ACCOUNTS,
    PAYMENT_METHOD_ACCOUNT_CODES,
    account_label,
    quantize_amount,
)


def _check_constraint(condition, name):
    """Support Django versions using either ``check`` or ``condition``."""
    keyword = 'condition' if DJANGO_VERSION >= (5, 1) else 'check'
    return models.CheckConstraint(**{keyword: condition}, name=name)


class Invoice(HasStatusMixin):
    """
    Factures avec gestion des lignes
    Uses centralized InvoiceStatus from core.status module
    """
    
    # Reference to the central status enum
    STATUS_ENUM = InvoiceStatus
    
    invoice_number = models.CharField(max_length=50, unique=True, blank=True, null=True)
    client = models.ForeignKey('clients.Client', on_delete=models.PROTECT, related_name='invoices')
    project = models.ForeignKey('projects.Project', on_delete=models.SET_NULL, null=True, blank=True, related_name='invoices')
    
    # Amount will be calculated from line items - kept for backward compatibility
    amount = models.DecimalField(max_digits=12, decimal_places=2, blank=True, null=True)
    tax_rate = models.DecimalField(max_digits=5, decimal_places=2, default=0, validators=[MinValueValidator(0), MaxValueValidator(100)], help_text='Taux de TVA en %')
    accounting_standard = models.CharField(max_length=20, default=ACCOUNTING_STANDARD)
    receivable_account_code = models.CharField(max_length=20, default=OHADA_ACCOUNTS["client_receivable"][0])
    revenue_account_code = models.CharField(max_length=20, default=OHADA_ACCOUNTS["service_revenue"][0])
    tax_account_code = models.CharField(max_length=20, default=OHADA_ACCOUNTS["vat_collected"][0])
    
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
    def outstanding_amount(self):
        paid = sum((payment.amount for payment in self.payments.all()), Decimal('0'))
        return max(self.total_amount - paid, Decimal('0'))

    @property
    def accounting_entries(self):
        return [
            {
                'account': self.receivable_account_code,
                'label': account_label(self.receivable_account_code) or 'Client',
                'debit': quantize_amount(self.total_amount),
                'credit': Decimal('0.00'),
            },
            {
                'account': self.revenue_account_code,
                'label': account_label(self.revenue_account_code) or 'Produits',
                'debit': Decimal('0.00'),
                'credit': quantize_amount(self.subtotal),
            },
            {
                'account': self.tax_account_code,
                'label': account_label(self.tax_account_code) or 'TVA collectee',
                'debit': Decimal('0.00'),
                'credit': quantize_amount(self.tax_amount),
            },
        ]
    
    @property
    def is_overdue(self):
        return self.status not in (InvoiceStatus.PAID, InvoiceStatus.CANCELLED) and self.due_date < timezone.now().date()
    
    @property
    def is_sent(self):
        """Check if invoice has been sent to client"""
        return self.sent_date is not None
    
    def save(self, *args, **kwargs):
        """Auto-generate invoice number and emit event when invoice is created"""
        from apps.finance.numbering import generate_invoice_number
        
        # Auto-generate invoice number if not provided
        if not self.invoice_number:
            self.invoice_number = generate_invoice_number()
        
        is_new = self.pk is None
        super().save(*args, **kwargs)
        if is_new:
            emit_new_invoice_event(self)

    def clean(self):
        from django.core.exceptions import ValidationError
        issue_date = self._meta.get_field('issue_date').to_python(self.issue_date)
        if self.due_date and issue_date and self.due_date < issue_date:
            raise ValidationError({'due_date': "L'échéance doit être postérieure ou égale à la date d'émission."})


class OriginalCurrency(models.Model):
    """``amount`` stays in USD, the reference currency of every report. When the
    money moved in another currency, what was actually exchanged is kept too."""

    original_currency = models.CharField('Devise de règlement', max_length=3, default='USD',
                                         choices=[('USD', 'USD'), ('CDF', 'CDF')])
    original_amount = models.DecimalField(
        "Montant dans la devise d'origine", max_digits=16, decimal_places=2, null=True, blank=True,
        validators=[MinValueValidator(Decimal('0.01'))],
        help_text="À remplir pour un règlement en CDF : le montant en USD est alors calculé au taux du jour.")
    exchange_rate = models.DecimalField('Taux appliqué', max_digits=16, decimal_places=6, default=1, editable=False)

    class Meta:
        abstract = True

    def convert(self, on):
        """Set ``amount`` and the rate from the original amount."""
        from apps.accounting.services import rate_for
        self.exchange_rate = rate_for(self.original_currency, on)
        if self.original_currency == 'USD':
            self.original_amount = None
        else:
            self.amount = quantize_amount(self.original_amount / self.exchange_rate)
        return self.amount


class Payment(OriginalCurrency):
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
    
    client = models.ForeignKey('clients.Client', on_delete=models.PROTECT, related_name='payments')
    invoice = models.ForeignKey(Invoice, on_delete=models.SET_NULL, null=True, blank=True, related_name='payments')
    
    amount = models.DecimalField(max_digits=12, decimal_places=2, validators=[MinValueValidator(Decimal('0.01'))])
    payment_method = models.CharField(max_length=20, choices=PAYMENT_METHOD)
    accounting_standard = models.CharField(max_length=20, default=ACCOUNTING_STANDARD)
    debit_account_code = models.CharField(max_length=20, blank=True)
    credit_account_code = models.CharField(max_length=20, default=OHADA_ACCOUNTS["client_receivable"][0])
    payment_date = models.DateField(default=timezone.now)
    reference = models.CharField(max_length=100, blank=True, help_text='Numéro de référence')
    
    notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    recorded_by = models.ForeignKey('accounts.User', on_delete=models.SET_NULL, null=True)
    
    class Meta:
        verbose_name = 'Paiement'
        verbose_name_plural = 'Paiements'
        ordering = ['-payment_date']
        constraints = [
            _check_constraint(models.Q(amount__gt=0), 'payment_amount_positive'),
        ]
    
    def __str__(self):
        return f"Paiement {self.amount} USD - {self.client.name}"

    @property
    def accounting_entries(self):
        debit_account = self.debit_account_code or PAYMENT_METHOD_ACCOUNT_CODES.get(
            self.payment_method,
            OHADA_ACCOUNTS["bank"][0],
        )
        amount = quantize_amount(self.amount)
        return [
            {
                'account': debit_account,
                'label': account_label(debit_account) or self.get_payment_method_display(),
                'debit': amount,
                'credit': Decimal('0.00'),
            },
            {
                'account': self.credit_account_code,
                'label': account_label(self.credit_account_code) or 'Clients',
                'debit': Decimal('0.00'),
                'credit': amount,
            },
        ]

    def save(self, *args, **kwargs):
        if not self.debit_account_code:
            self.debit_account_code = PAYMENT_METHOD_ACCOUNT_CODES.get(
                self.payment_method,
                OHADA_ACCOUNTS["bank"][0],
            )
        super().save(*args, **kwargs)
        self.sync_invoice_status()

    def clean(self):
        from django.core.exceptions import ValidationError
        if self.invoice_id and self.client_id and self.invoice.client_id != self.client_id:
            raise ValidationError({'client': "Le client doit correspondre à celui de la facture."})
        if self.invoice_id and self.amount is not None:
            paid = self.invoice.payments.exclude(pk=self.pk).aggregate(total=models.Sum('amount'))['total'] or Decimal('0')
            if paid + self.amount > self.invoice.total_amount:
                raise ValidationError({'amount': "Le paiement dépasse le reste dû de la facture."})

    def sync_invoice_status(self):
        if not self.invoice_id:
            return
        invoice = Invoice.objects.get(pk=self.invoice_id)
        paid = invoice.payments.aggregate(total=models.Sum('amount'))['total'] or Decimal('0')
        status = (
            InvoiceStatus.PAID if paid >= invoice.total_amount
            else InvoiceStatus.PARTIALLY_PAID if paid > 0
            else invoice.status
        )
        if invoice.status != status:
            Invoice.objects.filter(pk=invoice.pk).update(status=status, updated_at=timezone.now())

    @classmethod
    def sync_status_for_invoice(cls, invoice_id):
        invoice = Invoice.objects.filter(pk=invoice_id).first()
        if not invoice:
            return
        paid = invoice.payments.aggregate(total=models.Sum('amount'))['total'] or Decimal('0')
        invoice.status = (
            InvoiceStatus.PAID if paid >= invoice.total_amount
            else InvoiceStatus.PARTIALLY_PAID if paid > 0
            else InvoiceStatus.OVERDUE if invoice.due_date < timezone.now().date() else InvoiceStatus.SENT
        )
        invoice.save(update_fields=['status', 'updated_at'])

    def delete(self, *args, **kwargs):
        invoice_id = self.invoice_id
        result = super().delete(*args, **kwargs)
        if invoice_id:
            self.sync_status_for_invoice(invoice_id)
        return result


class Expense(OriginalCurrency):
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
    amount = models.DecimalField(max_digits=12, decimal_places=2, validators=[MinValueValidator(Decimal('0.01'))])
    accounting_standard = models.CharField(max_length=20, default=ACCOUNTING_STANDARD)
    ohada_account_code = models.CharField(max_length=20, blank=True)
    expense_date = models.DateField(default=timezone.now)
    project = models.ForeignKey('projects.Project', on_delete=models.SET_NULL, null=True, blank=True, related_name='expenses')
    
    receipt = models.FileField(
        upload_to='receipts/', blank=True, null=True,
        validators=[
            FileExtensionValidator(allowed_extensions=[
                'pdf', 'jpg', 'jpeg', 'png', 'doc', 'docx',
            ]),
            validate_document_size,
        ],
    )
    notes = models.TextField(blank=True)
    
    created_at = models.DateTimeField(auto_now_add=True)
    recorded_by = models.ForeignKey('accounts.User', on_delete=models.SET_NULL, null=True)
    
    class Meta:
        verbose_name = 'Dépense'
        verbose_name_plural = 'Dépenses'
        ordering = ['-expense_date']
        constraints = [
            _check_constraint(models.Q(amount__gt=0), 'expense_amount_positive'),
        ]
    
    def __str__(self):
        return f"{self.get_category_display()} - {self.amount} USD"

    @property
    def ohada_account_label(self):
        return account_label(self.ohada_account_code)

    @property
    def accounting_entries(self):
        account = self.ohada_account_code or EXPENSE_CATEGORY_ACCOUNT_CODES.get(
            self.category,
            OHADA_ACCOUNTS["other_expense"][0],
        )
        amount = quantize_amount(self.amount)
        return [
            {
                'account': account,
                'label': account_label(account) or self.get_category_display(),
                'debit': amount,
                'credit': Decimal('0.00'),
            },
            {
                'account': OHADA_ACCOUNTS["cash"][0],
                'label': OHADA_ACCOUNTS["cash"][1],
                'debit': Decimal('0.00'),
                'credit': amount,
            },
        ]

    def save(self, *args, **kwargs):
        if not self.ohada_account_code:
            self.ohada_account_code = EXPENSE_CATEGORY_ACCOUNT_CODES.get(
                self.category,
                OHADA_ACCOUNTS["other_expense"][0],
            )
        super().save(*args, **kwargs)


class FinancialReport(models.Model):
    """
    Rapports financiers mensuels
    """
    month = models.DateField()
    total_revenue = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    total_expenses = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    net_profit = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    accounting_standard = models.CharField(max_length=20, default=ACCOUNTING_STANDARD)
    ohada_summary = models.JSONField(default=dict, blank=True)
    
    report_file = models.FileField(
        upload_to='financial_reports/', blank=True, null=True,
        validators=[
            FileExtensionValidator(allowed_extensions=[
                'pdf', 'xls', 'xlsx', 'csv', 'doc', 'docx',
            ]),
            validate_document_size,
        ],
    )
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


class Transaction(models.Model):
    """
    Transactions financières externes (non liées à une facture ou proforma).
    Apports en capital, emprunts, autres revenus/dépenses.
    """
    EXTERNAL_TYPE = [
        ('income', 'Revenu'),
        ('expense', 'Dépense'),
    ]

    CATEGORY_CHOICES = [
        ('capital', 'Apport en capital'),
        ('loan', 'Emprunt'),
        ('donation', 'Don / Libéralité'),
        ('grant', 'Subvention'),
        ('other_income', 'Autre revenu'),
        ('receivable', 'Créance'),
        ('receivable_payment', 'Encaissement de créance'),
        ('supplier_invoice', 'Facture fournisseur'),
        ('subscription', 'Abonnement'),
        ('debt', 'Dette'),
        ('debt_payment', 'Paiement de dette'),
        ('owners_draw', 'Prélèvement'),
        ('loan_repayment', 'Remboursement d\'emprunt'),
        ('other', 'Autre'),
    ]

    STATUS_CHOICES = [
        ('pending', 'En attente'),
        ('partial', 'Partiel'),
        ('paid', 'Payé'),
        ('cancelled', 'Annulé'),
    ]

    RECURRENCE_CHOICES = [
        ('none', 'Non récurrent'),
        ('monthly', 'Mensuel'),
        ('quarterly', 'Trimestriel'),
        ('yearly', 'Annuel'),
    ]

    description = models.CharField(max_length=255, verbose_name='Description')
    amount = models.DecimalField(max_digits=12, decimal_places=2, validators=[MinValueValidator(Decimal('0.01'))], verbose_name='Montant')
    paid_amount = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal('0.00'), validators=[MinValueValidator(0)], verbose_name='Montant payé')
    transaction_type = models.CharField(max_length=20, choices=EXTERNAL_TYPE, verbose_name='Type')
    category = models.CharField(max_length=20, choices=CATEGORY_CHOICES, verbose_name='Catégorie')
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending', verbose_name='Statut')
    counterparty_name = models.CharField(max_length=255, blank=True, verbose_name='Fournisseur / tiers')
    reference = models.CharField(max_length=100, blank=True, verbose_name='Référence')
    ohada_account_code = models.CharField(max_length=20, verbose_name='Compte OHADA')
    ohada_account_label = models.CharField(max_length=100, blank=True, verbose_name='Libellé compte')
    transaction_date = models.DateField(default=timezone.now, verbose_name='Date')
    due_date = models.DateField(null=True, blank=True, verbose_name='Date d\'échéance')
    paid_date = models.DateField(null=True, blank=True, verbose_name='Date de paiement')
    recurrence = models.CharField(max_length=20, choices=RECURRENCE_CHOICES, default='none', verbose_name='Récurrence')
    notes = models.TextField(blank=True, verbose_name='Notes')

    created_by = models.ForeignKey('accounts.User', on_delete=models.SET_NULL, null=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'Transaction'
        verbose_name_plural = 'Transactions'
        ordering = ['-transaction_date']
        constraints = [
            _check_constraint(models.Q(amount__gt=0), 'external_amount_positive'),
            _check_constraint(models.Q(paid_amount__gte=0), 'external_paid_non_negative'),
            _check_constraint(models.Q(paid_amount__lte=models.F('amount')), 'external_paid_not_over_amount'),
        ]

    def __str__(self):
        direction = 'Entrée' if self.transaction_type == 'income' else 'Sortie'
        return f"{direction} {self.amount} USD - {self.description[:50]}"

    @property
    def outstanding_amount(self):
        return max(quantize_amount(self.amount) - quantize_amount(self.paid_amount), Decimal('0.00'))

    @property
    def is_overdue(self):
        return (
            self.status in ('pending', 'partial')
            and self.due_date is not None
            and self.due_date < timezone.now().date()
            and self.outstanding_amount > 0
        )

    @property
    def days_overdue(self):
        if not self.is_overdue:
            return 0
        return (timezone.now().date() - self.due_date).days

    @property
    def is_debt_like(self):
        return self.category in ('loan', 'debt', 'debt_payment', 'supplier_invoice', 'subscription', 'loan_repayment')

    @property
    def is_receivable_like(self):
        return self.category in ('receivable', 'receivable_payment')

    @property
    def accounting_entries(self):
        cash_account = OHADA_ACCOUNTS["bank"][0]
        balance_accounts = {
            'capital': ('101', 'Capital'),
            'loan': ('164', 'Emprunts'),
            'receivable': (OHADA_ACCOUNTS["client_receivable"][0], 'Clients'),
            'receivable_payment': (OHADA_ACCOUNTS["client_receivable"][0], 'Clients'),
            'supplier_invoice': ('401', 'Fournisseurs'),
            'debt': ('16', 'Dettes financières'),
            'debt_payment': ('16', 'Dettes financières'),
            'loan_repayment': ('164', 'Emprunts'),
            'owners_draw': ('108', 'Compte de l exploitant'),
        }
        account, label = balance_accounts.get(
            self.category,
            (self.ohada_account_code, self.ohada_account_label or 'Compte externe'),
        )
        amount = quantize_amount(self.amount)
        if self.transaction_type == 'income':
            return [
                {'account': cash_account, 'label': OHADA_ACCOUNTS["bank"][1], 'debit': amount, 'credit': Decimal('0.00')},
                {'account': account, 'label': label, 'debit': Decimal('0.00'), 'credit': amount},
            ]
        return [
            {'account': account, 'label': label, 'debit': amount, 'credit': Decimal('0.00')},
            {'account': cash_account, 'label': OHADA_ACCOUNTS["bank"][1], 'debit': Decimal('0.00'), 'credit': amount},
        ]

    def clean(self):
        from django.core.exceptions import ValidationError
        if self.paid_amount > self.amount:
            raise ValidationError({'paid_amount': "Le montant payé ne peut pas dépasser le montant de la transaction."})
        if self.due_date and self.transaction_date and self.due_date < self.transaction_date:
            raise ValidationError({'due_date': "L'échéance doit être postérieure ou égale à la date de l'opération."})

    def save(self, *args, **kwargs):
        if self.paid_amount >= self.amount:
            self.status = 'paid'
            if not self.paid_date:
                self.paid_date = timezone.now().date()
        elif self.paid_amount > 0:
            self.status = 'partial'
        super().save(*args, **kwargs)


# Temporary import compatibility while legacy expense workflows are consolidated.
ExternalTransaction = Transaction


class InvoiceLineItem(models.Model):
    """
    Ligne de facturation avec libellé, quantité et total
    """
    
    invoice = models.ForeignKey(Invoice, on_delete=models.CASCADE, related_name='line_items')
    
    # Line description
    libelle = models.CharField(max_length=255, verbose_name='Libellé')
    
    # Quantity and unit
    quantity = models.DecimalField(max_digits=10, decimal_places=2, default=1, validators=[MinValueValidator(Decimal('0.01'))])
    
    # Unit price and total
    unit_price = models.DecimalField(max_digits=12, decimal_places=2)
    
    # Discount (optional)
    discount_percent = models.DecimalField(max_digits=5, decimal_places=2, default=0, validators=[MinValueValidator(0), MaxValueValidator(100)], help_text='Remise en %')
    
    # Ordering
    order = models.PositiveIntegerField(default=0)
    
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        verbose_name = 'Ligne de Facture'
        verbose_name_plural = 'Lignes de Facture'
        ordering = ['order', 'created_at']
        constraints = [
            _check_constraint(models.Q(quantity__gt=0), 'invoice_line_quantity_positive'),
            _check_constraint(models.Q(unit_price__gte=0), 'invoice_line_price_non_negative'),
            _check_constraint(models.Q(discount_percent__gte=0, discount_percent__lte=100), 'invoice_line_discount_valid'),
        ]
    
    def __str__(self):
        return f"{self.libelle} x {self.quantity}"
    
    @property
    def total(self):
        """Calculate line total with discount"""
        subtotal = self.quantity * self.unit_price
        discount = (subtotal * self.discount_percent) / 100
        return subtotal - discount


class Proforma(HasStatusMixin):
    """
    Factures pro-forma avec gestion des lignes
    Preliminary invoices sent before project delivery
    """
    
    # Reference to the central status enum
    STATUS_ENUM = InvoiceStatus
    
    proforma_number = models.CharField(max_length=50, unique=True, db_index=True, blank=True, null=True)
    client = models.ForeignKey('clients.Client', on_delete=models.PROTECT, related_name='proformas')
    project = models.ForeignKey('projects.Project', on_delete=models.SET_NULL, null=True, blank=True, related_name='proformas')
    
    # Financial details - kept for backward compatibility
    amount = models.DecimalField(max_digits=12, decimal_places=2, blank=True, null=True, validators=[MinValueValidator(0)], help_text='Montant HT')
    tax_rate = models.DecimalField(max_digits=5, decimal_places=2, default=0, validators=[MinValueValidator(0), MaxValueValidator(100)], help_text='Taux de TVA en %')
    currency = models.CharField(max_length=3, default='USD', help_text='Devise (USD, EUR, etc)')
    accounting_standard = models.CharField(max_length=20, default=ACCOUNTING_STANDARD)
    receivable_account_code = models.CharField(max_length=20, default=OHADA_ACCOUNTS["client_receivable"][0])
    revenue_account_code = models.CharField(max_length=20, default=OHADA_ACCOUNTS["service_revenue"][0])
    tax_account_code = models.CharField(max_length=20, default=OHADA_ACCOUNTS["vat_collected"][0])
    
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

    def clean(self):
        from django.core.exceptions import ValidationError
        issue_date = self._meta.get_field('issue_date').to_python(self.issue_date)
        if self.expiry_date and issue_date and self.expiry_date < issue_date:
            raise ValidationError({'expiry_date': "La date d'expiration doit être postérieure ou égale à la date d'émission."})
    
    @property
    def subtotal(self):
        """Calculate subtotal from line items"""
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
    def accounting_preview(self):
        return [
            {
                'account': self.receivable_account_code,
                'label': account_label(self.receivable_account_code) or 'Client',
                'debit': quantize_amount(self.total_amount),
                'credit': Decimal('0.00'),
            },
            {
                'account': self.revenue_account_code,
                'label': account_label(self.revenue_account_code) or 'Produits',
                'debit': Decimal('0.00'),
                'credit': quantize_amount(self.subtotal),
            },
            {
                'account': self.tax_account_code,
                'label': account_label(self.tax_account_code) or 'TVA collectee',
                'debit': Decimal('0.00'),
                'credit': quantize_amount(self.tax_amount),
            },
        ]
    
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
        from apps.finance.numbering import generate_proforma_number
        
        # Auto-generate proforma number if not provided
        if not self.proforma_number:
            self.proforma_number = generate_proforma_number()
        
        super().save(*args, **kwargs)
    
    def convert_to_invoice(self, user=None):
        """
        Convert this proforma to an actual invoice.
        Returns the created Invoice instance and copies line items.
        """
        from datetime import timedelta
        
        if self.converted_to_invoice:
            return self.converted_to_invoice
        
        # Generate invoice number
        from apps.finance.numbering import generate_invoice_number
        invoice_number = generate_invoice_number()
        
        # Create invoice from proforma
        invoice = Invoice.objects.create(
            invoice_number=invoice_number,
            client=self.client,
            project=self.project,
            amount=self.amount,
            tax_rate=self.tax_rate,
            accounting_standard=self.accounting_standard,
            receivable_account_code=self.receivable_account_code,
            revenue_account_code=self.revenue_account_code,
            tax_account_code=self.tax_account_code,
            issue_date=timezone.now().date(),
            due_date=timezone.now().date() + timedelta(days=30),
            status=InvoiceStatus.SENT,
            notes=f'Converted from Proforma {self.proforma_number}\n\n{self.notes}',
            created_by=user or self.created_by,
        )
        
        # Copy line items from proforma to invoice
        proforma_lines = ProformaLineItem.objects.filter(proforma=self)
        for pline in proforma_lines:
            InvoiceLineItem.objects.create(
                invoice=invoice,
                libelle=pline.libelle,
                quantity=pline.quantity,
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


class ProformaLineItem(models.Model):
    """
    Ligne de proforma avec libellé, quantité et total
    """
    
    proforma = models.ForeignKey(Proforma, on_delete=models.CASCADE, related_name='line_items')
    
    # Line description
    libelle = models.CharField(max_length=255, verbose_name='Libellé')
    
    # Quantity and unit
    quantity = models.DecimalField(max_digits=10, decimal_places=2, default=1, validators=[MinValueValidator(Decimal('0.01'))])
    
    # Unit price and total
    unit_price = models.DecimalField(max_digits=12, decimal_places=2)
    
    # Discount (optional)
    discount_percent = models.DecimalField(max_digits=5, decimal_places=2, default=0, validators=[MinValueValidator(0), MaxValueValidator(100)], help_text='Remise en %')
    
    # Ordering
    order = models.PositiveIntegerField(default=0)
    
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        verbose_name = 'Ligne de Proforma'
        verbose_name_plural = 'Lignes de Proforma'
        ordering = ['order', 'created_at']
        constraints = [
            _check_constraint(models.Q(quantity__gt=0), 'proforma_line_quantity_positive'),
            _check_constraint(models.Q(unit_price__gte=0), 'proforma_line_price_non_negative'),
            _check_constraint(models.Q(discount_percent__gte=0, discount_percent__lte=100), 'proforma_line_discount_valid'),
        ]
    
    def __str__(self):
        return f"{self.libelle} x {self.quantity}"
    
    @property
    def total(self):
        """Calculate line total with discount"""
        subtotal = self.quantity * self.unit_price
        discount = (subtotal * self.discount_percent) / 100
        return subtotal - discount


class Award(models.Model):
    """
    Prix et récompenses obtenus
    """
    title = models.CharField(max_length=200, verbose_name='Titre de la récompense')
    organization = models.CharField(max_length=200, verbose_name='Organisation décernante')
    award_date = models.DateField(verbose_name='Date de remise')
    description = models.TextField(blank=True, verbose_name='Description')
    amount = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True, verbose_name='Montant/prix en USD')
    category = models.CharField(max_length=100, blank=True, verbose_name='Catégorie')
    certificate = models.FileField(upload_to='awards/', blank=True, null=True, verbose_name='Certificat')
    notes = models.TextField(blank=True, verbose_name='Notes')
    is_public = models.BooleanField(default=True, verbose_name='Publier sur le site')
    created_at = models.DateTimeField(auto_now_add=True)
    created_by = models.ForeignKey('accounts.User', on_delete=models.SET_NULL, null=True)

    class Meta:
        verbose_name = 'Prix et récompense'
        verbose_name_plural = 'Prix et récompenses'
        ordering = ['-award_date']

    def __str__(self):
        return f"{self.title} - {self.organization}"
