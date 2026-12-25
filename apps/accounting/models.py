"""Double-entry ledger. ``finance`` keeps the commercial documents; every one of
them is posted here as a balanced, immutable journal entry."""
from decimal import Decimal

from django.conf import settings
from django.contrib.contenttypes.fields import GenericForeignKey
from django.contrib.contenttypes.models import ContentType
from django.core.exceptions import ValidationError
from django.core.validators import FileExtensionValidator, MinValueValidator
from django.db import models
from django.db.models import F, Q, Sum
from django.utils import timezone

from apps.organization.models import Stamped
from apps.core.utils.validators import validate_document_size

USER = settings.AUTH_USER_MODEL
CURRENCIES = [('USD', 'Dollar américain (USD)'), ('CDF', 'Franc congolais (CDF)')]
ZERO = Decimal('0.00')
AMOUNT = dict(max_digits=16, decimal_places=2)
POSITIVE = dict(validators=[MinValueValidator(Decimal('0.01'))], **AMOUNT)


class Sequence(models.Model):
    """Gapless numbering: the row is locked while the next number is taken."""

    key = models.CharField(max_length=50, unique=True)
    value = models.PositiveIntegerField(default=0)

    def __str__(self):
        return f'{self.key}: {self.value}'


class LedgerQuerySet(models.QuerySet):
    """Bulk updates would bypass the immutability checks made in ``save``."""

    def update(self, **kwargs):
        raise ValidationError("Le grand livre ne se modifie pas en masse : passez une extourne.")


class Account(Stamped):
    TYPES = [('asset', 'Actif'), ('liability', 'Passif'), ('equity', 'Capitaux propres'), ('income', 'Produits'),
             ('expense', 'Charges')]
    code = models.CharField('Numéro', max_length=20, unique=True)
    name = models.CharField('Intitulé', max_length=200)
    account_type = models.CharField('Nature', max_length=20, choices=TYPES)
    parent = models.ForeignKey('self', on_delete=models.PROTECT, null=True, blank=True, related_name='children',
                               verbose_name='Compte parent')
    is_active = models.BooleanField('Actif', default=True)
    description = models.TextField('Description', blank=True)

    class Meta:
        ordering = ['code']
        verbose_name = 'Compte'
        verbose_name_plural = 'Plan comptable'

    def __str__(self):
        return f'{self.code} — {self.name}'

    @property
    def is_debit_normal(self):
        return self.account_type in ('asset', 'expense')

    def balance(self, start=None, end=None):
        lines = JournalLine.objects.filter(account=self, entry__status__in=JournalEntry.LEDGER)
        if start:
            lines = lines.filter(entry__date__gte=start)
        if end:
            lines = lines.filter(entry__date__lte=end)
        total = lines.aggregate(d=Sum('base_debit'), c=Sum('base_credit'))
        net = (total['d'] or ZERO) - (total['c'] or ZERO)
        return net if self.is_debit_normal else -net

    def clean(self):
        if self.pk and self.lines.exists():
            old = Account.objects.get(pk=self.pk)
            if (old.code, old.account_type) != (self.code, self.account_type):
                raise ValidationError('Le numéro et la nature d’un compte mouvementé ne peuvent plus changer.')


class Period(Stamped):
    STATUS = [('open', 'Ouverte'), ('closed', 'Clôturée')]
    name = models.CharField('Nom', max_length=100, unique=True)
    start_date = models.DateField('Début')
    end_date = models.DateField('Fin')
    status = models.CharField('Statut', max_length=10, choices=STATUS, default='open', editable=False)
    closed_by = models.ForeignKey(USER, on_delete=models.SET_NULL, null=True, blank=True, editable=False,
                                  related_name='+', verbose_name='Clôturée par')
    closed_at = models.DateTimeField('Clôturée le', null=True, blank=True, editable=False)

    class Meta:
        ordering = ['-start_date']
        verbose_name = 'Période comptable'
        verbose_name_plural = 'Périodes comptables'
        constraints = [models.CheckConstraint(condition=Q(end_date__gte=F('start_date')), name='acc_period_dates')]

    def __str__(self):
        return self.name

    def clean(self):
        if self.start_date and self.end_date:
            if self.end_date < self.start_date:
                raise ValidationError({'end_date': 'La fin doit suivre le début.'})
            if Period.objects.filter(start_date__lte=self.end_date, end_date__gte=self.start_date).exclude(
                    pk=self.pk).exists():
                raise ValidationError('Cette période en chevauche une autre.')


class ExchangeRate(Stamped):
    """Units of ``currency`` for one unit of the base currency (e.g. 2 800 CDF = 1 USD)."""

    currency = models.CharField('Devise', max_length=3, choices=[c for c in CURRENCIES if c[0] != 'USD'],
                                default='CDF')
    rate = models.DecimalField('Taux pour 1 USD', max_digits=16, decimal_places=6,
                               validators=[MinValueValidator(Decimal('0.000001'))])
    valid_from = models.DateField('Applicable dès le', default=timezone.localdate)
    source = models.CharField('Source', max_length=150, blank=True)

    class Meta:
        ordering = ['-valid_from', 'currency']
        verbose_name = 'Taux de change'
        verbose_name_plural = 'Taux de change'
        constraints = [models.UniqueConstraint(fields=['currency', 'valid_from'], name='acc_unique_rate_date',
                                               violation_error_message='Un taux existe déjà à cette date.')]

    def __str__(self):
        return f'1 USD = {self.rate.normalize():f} {self.currency}'


class JournalEntry(Stamped):
    STATUS = [('draft', 'Brouillon'), ('pending', 'À approuver'), ('posted', 'Validée'), ('reversed', 'Extournée')]
    LEDGER = ('posted', 'reversed')   # a reversed entry stays in the ledger, offset by its reversal
    JOURNALS = [('general', 'Opérations diverses'), ('sales', 'Ventes'), ('purchases', 'Achats'),
                ('treasury', 'Trésorerie'), ('payroll', 'Paie')]

    number = models.CharField('Numéro', max_length=30, unique=True, null=True, editable=False)
    journal = models.CharField('Journal', max_length=20, choices=JOURNALS, default='general')
    date = models.DateField('Date', default=timezone.localdate)
    description = models.CharField('Libellé', max_length=255)
    reference = models.CharField('Référence', max_length=100, blank=True)
    currency = models.CharField('Devise', max_length=3, choices=CURRENCIES, default='USD')
    exchange_rate = models.DecimalField('Taux appliqué', max_digits=16, decimal_places=6, default=1, editable=False)
    status = models.CharField('Statut', max_length=10, choices=STATUS, default='draft', editable=False)
    reversal_of = models.OneToOneField('self', on_delete=models.PROTECT, null=True, blank=True, editable=False,
                                       related_name='reversal', verbose_name='Extourne de')
    source_type = models.ForeignKey(ContentType, on_delete=models.PROTECT, null=True, blank=True, editable=False)
    source_id = models.PositiveBigIntegerField(null=True, blank=True, editable=False)
    source = GenericForeignKey('source_type', 'source_id')
    source_event = models.CharField(max_length=100, blank=True, null=True, unique=True, editable=False)
    posted_by = models.ForeignKey(USER, on_delete=models.PROTECT, null=True, blank=True, editable=False,
                                  related_name='posted_entries', verbose_name='Validée par')
    posted_at = models.DateTimeField('Validée le', null=True, blank=True, editable=False)

    objects = LedgerQuerySet.as_manager()

    class Meta:
        ordering = ['-date', '-pk']
        verbose_name = 'Écriture'
        verbose_name_plural = 'Journal des écritures'
        indexes = [models.Index(fields=['status', 'date'], name='acc_entry_status_date_idx'),
                   models.Index(fields=['source_type', 'source_id'], name='acc_entry_source_idx')]

    def __str__(self):
        return f'{self.number or "Brouillon"} — {self.description}'

    @property
    def total(self):
        return self.lines.aggregate(t=Sum('debit'))['t'] or ZERO

    def _assert_mutable(self):
        if self.pk and JournalEntry.objects.filter(pk=self.pk, status__in=self.LEDGER).exists():
            raise ValidationError('Une écriture validée est immuable : passez une extourne.')

    def save(self, *args, _service=False, **kwargs):
        if not _service:
            self._assert_mutable()
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        self._assert_mutable()
        return super().delete(*args, **kwargs)


class JournalLine(models.Model):
    entry = models.ForeignKey(JournalEntry, on_delete=models.CASCADE, related_name='lines', verbose_name='Écriture')
    account = models.ForeignKey(Account, on_delete=models.PROTECT, related_name='lines', verbose_name='Compte')
    label = models.CharField('Libellé', max_length=255, blank=True)
    debit = models.DecimalField('Débit', default=ZERO, validators=[MinValueValidator(ZERO)], **AMOUNT)
    credit = models.DecimalField('Crédit', default=ZERO, validators=[MinValueValidator(ZERO)], **AMOUNT)
    base_debit = models.DecimalField('Débit (USD)', default=ZERO, editable=False, **AMOUNT)
    base_credit = models.DecimalField('Crédit (USD)', default=ZERO, editable=False, **AMOUNT)
    project = models.ForeignKey('projects.Project', on_delete=models.PROTECT, null=True, blank=True,
                                related_name='journal_lines', verbose_name='Projet')
    department = models.ForeignKey('internships.Department', on_delete=models.PROTECT, null=True, blank=True,
                                   related_name='journal_lines', verbose_name='Département')

    objects = LedgerQuerySet.as_manager()

    class Meta:
        ordering = ['pk']
        verbose_name = "Ligne d'écriture"
        verbose_name_plural = "Lignes d'écriture"
        constraints = [models.CheckConstraint(
            condition=(Q(debit__gt=0, credit=0) | Q(debit=0, credit__gt=0)), name='acc_line_one_side',
            violation_error_message='Une ligne porte soit un débit, soit un crédit.')]

    def __str__(self):
        return f'{self.account} : {self.debit or -self.credit}'

    def save(self, *args, _service=False, **kwargs):
        if not _service:
            self.entry._assert_mutable()
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        self.entry._assert_mutable()
        return super().delete(*args, **kwargs)


class TreasuryAccount(Stamped):
    KINDS = [('cash', 'Caisse'), ('bank', 'Banque'), ('mobile', 'Monnaie électronique')]
    name = models.CharField('Nom', max_length=150, unique=True)
    kind = models.CharField('Type', max_length=10, choices=KINDS)
    currency = models.CharField('Devise', max_length=3, choices=CURRENCIES, default='USD')
    account = models.ForeignKey(Account, on_delete=models.PROTECT, related_name='treasury_accounts',
                                limit_choices_to={'account_type': 'asset'}, verbose_name='Compte comptable')
    bank_name = models.CharField('Établissement', max_length=150, blank=True)
    account_number = models.CharField('Numéro de compte', max_length=100, blank=True)
    is_active = models.BooleanField('Actif', default=True)

    class Meta:
        ordering = ['kind', 'name']
        verbose_name = 'Caisse ou banque'
        verbose_name_plural = 'Caisses et banques'

    def __str__(self):
        return f'{self.name} ({self.currency})'

    @property
    def balance(self):
        """Balance in the account's own currency."""
        total = JournalLine.objects.filter(
            account=self.account, entry__status__in=JournalEntry.LEDGER, entry__currency=self.currency,
        ).aggregate(d=Sum('debit'), c=Sum('credit'))
        return (total['d'] or ZERO) - (total['c'] or ZERO)

    @property
    def balance_label(self):
        return f'{self.balance:.2f} {self.currency}'


class Budget(Stamped):
    STATUS = [('draft', 'Brouillon'), ('pending', 'À approuver'), ('approved', 'Approuvé'), ('closed', 'Clos')]
    name = models.CharField('Nom', max_length=200)
    project = models.ForeignKey('projects.Project', on_delete=models.PROTECT, null=True, blank=True,
                                related_name='budgets', verbose_name='Projet')
    department = models.ForeignKey('internships.Department', on_delete=models.PROTECT, null=True, blank=True,
                                   related_name='budgets', verbose_name='Département')
    start_date = models.DateField('Début')
    end_date = models.DateField('Fin')
    status = models.CharField('Statut', max_length=10, choices=STATUS, default='draft', editable=False)
    approved_by = models.ForeignKey(USER, on_delete=models.SET_NULL, null=True, blank=True, editable=False,
                                    related_name='+', verbose_name='Approuvé par')
    notes = models.TextField('Notes', blank=True)

    class Meta:
        ordering = ['-start_date', 'name']
        verbose_name = 'Budget'
        verbose_name_plural = 'Budgets'

    def __str__(self):
        return self.name

    @property
    def planned(self):
        return self.lines.aggregate(t=Sum('amount'))['t'] or ZERO

    @property
    def spent(self):
        return sum((line.actual for line in self.lines.select_related('account', 'budget')), ZERO)

    @property
    def consumption(self):
        return round(self.spent * 100 / self.planned) if self.planned else 0

    @property
    def consumption_label(self):
        return f'{self.consumption} %'

    def clean(self):
        if self.start_date and self.end_date and self.end_date < self.start_date:
            raise ValidationError({'end_date': 'La fin doit suivre le début.'})
        if self.project_id and self.department_id:
            raise ValidationError('Un budget porte sur un projet ou un département, pas les deux.')


class BudgetLine(models.Model):
    budget = models.ForeignKey(Budget, on_delete=models.CASCADE, related_name='lines', verbose_name='Budget')
    account = models.ForeignKey(Account, on_delete=models.PROTECT, related_name='budget_lines',
                                limit_choices_to={'account_type': 'expense'}, verbose_name='Compte de charge')
    amount = models.DecimalField('Montant prévu (USD)', **POSITIVE)

    class Meta:
        ordering = ['account__code']
        verbose_name = 'Ligne budgétaire'
        verbose_name_plural = 'Lignes budgétaires'
        constraints = [models.UniqueConstraint(fields=['budget', 'account'], name='acc_unique_budget_account',
                                               violation_error_message='Ce compte est déjà budgété.')]

    def __str__(self):
        return f'{self.account}'

    @property
    def actual(self):
        lines = JournalLine.objects.filter(account=self.account, entry__status__in=JournalEntry.LEDGER,
                                           entry__date__range=(self.budget.start_date, self.budget.end_date))
        if self.budget.project_id:
            lines = lines.filter(project=self.budget.project_id)
        if self.budget.department_id:
            lines = lines.filter(department=self.budget.department_id)
        total = lines.aggregate(d=Sum('base_debit'), c=Sum('base_credit'))
        return (total['d'] or ZERO) - (total['c'] or ZERO)

    @property
    def remaining(self):
        return self.amount - self.actual


class Supplier(Stamped):
    name = models.CharField('Nom', max_length=200, unique=True)
    email = models.EmailField('E-mail', blank=True)
    phone = models.CharField('Téléphone', max_length=50, blank=True)
    tax_number = models.CharField('Numéro fiscal', max_length=100, blank=True)
    address = models.TextField('Adresse', blank=True)
    is_active = models.BooleanField('Actif', default=True)

    class Meta:
        ordering = ['name']
        verbose_name = 'Fournisseur'
        verbose_name_plural = 'Fournisseurs'

    def __str__(self):
        return self.name


class SupplierBill(Stamped):
    STATUS = [('draft', 'Brouillon'), ('pending', 'À approuver'), ('approved', 'À payer'),
              ('partial', 'Partiellement payée'), ('paid', 'Payée'), ('rejected', 'Rejetée')]
    supplier = models.ForeignKey(Supplier, on_delete=models.PROTECT, related_name='bills', verbose_name='Fournisseur')
    bill_number = models.CharField('Numéro de facture', max_length=100)
    description = models.CharField('Objet', max_length=255)
    expense_account = models.ForeignKey(Account, on_delete=models.PROTECT, related_name='bills',
                                        limit_choices_to={'account_type__in': ['expense', 'asset']},
                                        verbose_name='Compte de charge')
    amount = models.DecimalField('Montant', **POSITIVE)
    currency = models.CharField('Devise', max_length=3, choices=CURRENCIES, default='USD')
    bill_date = models.DateField('Date', default=timezone.localdate)
    due_date = models.DateField('Échéance')
    project = models.ForeignKey('projects.Project', on_delete=models.PROTECT, null=True, blank=True,
                                related_name='supplier_bills', verbose_name='Projet')
    department = models.ForeignKey('internships.Department', on_delete=models.PROTECT, null=True, blank=True,
                                   related_name='supplier_bills', verbose_name='Département')
    document = models.FileField('Justificatif', upload_to='accounting/bills/', blank=True, validators=[
        FileExtensionValidator(['pdf', 'jpg', 'jpeg', 'png']), validate_document_size])
    status = models.CharField('Statut', max_length=10, choices=STATUS, default='draft', editable=False)
    approved_by = models.ForeignKey(USER, on_delete=models.SET_NULL, null=True, blank=True, editable=False,
                                    related_name='+', verbose_name='Approuvée par')

    class Meta:
        ordering = ['due_date']
        verbose_name = 'Facture fournisseur'
        verbose_name_plural = 'Factures fournisseurs'
        constraints = [models.UniqueConstraint(fields=['supplier', 'bill_number'], name='acc_unique_supplier_bill',
                                               violation_error_message='Cette facture est déjà enregistrée.')]

    def __str__(self):
        return f'{self.bill_number} — {self.supplier}'

    @property
    def paid(self):
        return self.payments.aggregate(t=Sum('amount'))['t'] or ZERO

    @property
    def outstanding(self):
        return ZERO if self.status == 'rejected' else self.amount - self.paid

    @property
    def is_overdue(self):
        return self.status in ('approved', 'partial') and self.due_date < timezone.localdate()

    def clean(self):
        if self.due_date and self.bill_date and self.due_date < self.bill_date:
            raise ValidationError({'due_date': "L'échéance doit suivre la date de facture."})


class SupplierPayment(Stamped):
    bill = models.ForeignKey(SupplierBill, on_delete=models.PROTECT, related_name='payments', verbose_name='Facture')
    treasury = models.ForeignKey(TreasuryAccount, on_delete=models.PROTECT, related_name='supplier_payments',
                                 verbose_name='Payé depuis')
    amount = models.DecimalField('Montant', help_text='Dans la devise de la facture.', **POSITIVE)
    date = models.DateField('Date', default=timezone.localdate)
    reference = models.CharField('Référence', max_length=100, blank=True)

    class Meta:
        ordering = ['-date', '-pk']
        verbose_name = 'Paiement fournisseur'
        verbose_name_plural = 'Paiements fournisseurs'

    def __str__(self):
        return f'{self.amount} {self.bill.currency} — {self.bill.supplier}'


class PayrollRun(Stamped):
    STATUS = [('draft', 'Brouillon'), ('pending', 'À approuver'), ('approved', 'Approuvée'), ('paid', 'Payée')]
    month = models.DateField('Mois', help_text="N'importe quel jour du mois concerné.")
    currency = models.CharField('Devise', max_length=3, choices=CURRENCIES, default='USD')
    status = models.CharField('Statut', max_length=10, choices=STATUS, default='draft', editable=False)
    approved_by = models.ForeignKey(USER, on_delete=models.SET_NULL, null=True, blank=True, editable=False,
                                    related_name='+', verbose_name='Approuvée par')
    paid_from = models.ForeignKey(TreasuryAccount, on_delete=models.PROTECT, null=True, blank=True, editable=False,
                                  related_name='payrolls', verbose_name='Payée depuis')
    paid_on = models.DateField('Payée le', null=True, blank=True, editable=False)

    class Meta:
        ordering = ['-month']
        verbose_name = 'Paie mensuelle'
        verbose_name_plural = 'Paies mensuelles'
        constraints = [models.UniqueConstraint(fields=['month', 'currency'], name='acc_unique_payroll',
                                               violation_error_message='La paie de ce mois existe déjà.')]

    def __str__(self):
        return f'Paie {self.month:%m/%Y} ({self.currency})'

    def clean(self):
        if self.month:
            self.month = self.month.replace(day=1)

    @property
    def gross(self):
        return sum((s.gross for s in self.payslips.all()), ZERO)

    @property
    def net(self):
        return sum((s.net for s in self.payslips.all()), ZERO)


class Payslip(models.Model):
    payroll = models.ForeignKey(PayrollRun, on_delete=models.CASCADE, related_name='payslips', verbose_name='Paie')
    employee = models.ForeignKey('hr.Employee', on_delete=models.PROTECT, related_name='payslips',
                                 verbose_name='Employé')
    base_salary = models.DecimalField('Salaire de base', validators=[MinValueValidator(ZERO)], **AMOUNT)
    bonuses = models.DecimalField('Primes', default=ZERO, validators=[MinValueValidator(ZERO)], **AMOUNT)
    social = models.DecimalField('Cotisations sociales', default=ZERO, validators=[MinValueValidator(ZERO)], **AMOUNT)
    tax = models.DecimalField('Impôt retenu', default=ZERO, validators=[MinValueValidator(ZERO)], **AMOUNT)
    other_deductions = models.DecimalField('Autres retenues', default=ZERO, validators=[MinValueValidator(ZERO)],
                                           **AMOUNT)

    class Meta:
        ordering = ['employee__last_name']
        verbose_name = 'Bulletin de paie'
        verbose_name_plural = 'Bulletins de paie'
        constraints = [models.UniqueConstraint(fields=['payroll', 'employee'], name='acc_unique_payslip')]

    def __str__(self):
        return f'{self.employee} — {self.payroll}'

    @property
    def gross(self):
        return self.base_salary + self.bonuses

    @property
    def net(self):
        return self.gross - self.social - self.tax - self.other_deductions

    def clean(self):
        if None not in (self.base_salary, self.bonuses, self.social, self.tax, self.other_deductions) and self.net < 0:
            raise ValidationError('Les retenues dépassent le salaire brut.')


class FinancialApproval(models.Model):
    DECISIONS = [('approved', 'Approuvé'), ('rejected', 'Rejeté')]
    content_type = models.ForeignKey(ContentType, on_delete=models.PROTECT)
    object_id = models.PositiveBigIntegerField()
    target = GenericForeignKey('content_type', 'object_id')
    target_label = models.CharField('Objet', max_length=255)
    decision = models.CharField('Décision', max_length=10, choices=DECISIONS)
    amount = models.DecimalField('Montant', null=True, blank=True, **AMOUNT)
    currency = models.CharField('Devise', max_length=3, blank=True)
    note = models.CharField('Commentaire', max_length=255, blank=True)
    decided_by = models.ForeignKey(USER, on_delete=models.PROTECT, related_name='financial_approvals',
                                   verbose_name='Décidé par')
    decided_at = models.DateTimeField('Date', auto_now_add=True)

    class Meta:
        ordering = ['-decided_at', '-pk']
        verbose_name = 'Décision financière'
        verbose_name_plural = 'Décisions financières'

    def __str__(self):
        return f'{self.get_decision_display()} — {self.target_label}'
