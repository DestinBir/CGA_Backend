"""Subscriptions to any product. The plan carries the billing model, so a school
paying per pupil and a company paying a flat fee use the same engine."""
from decimal import Decimal

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.db.models import Sum
from django.utils import timezone

from apps.access.models import AppendOnlyModel
from apps.organization.models import Stamped

USER = settings.AUTH_USER_MODEL
CURRENCIES = [('USD', 'USD'), ('CDF', 'CDF')]
ZERO = Decimal('0')
MONEY = dict(max_digits=14, decimal_places=2, validators=[MinValueValidator(ZERO)])


class Customer(Stamped):
    """Someone who uses a product. Linked to a CGA client only when CGA bills them."""

    product = models.ForeignKey('products.Product', on_delete=models.PROTECT, related_name='customers', verbose_name='Produit')
    name = models.CharField('Nom', max_length=200)
    email = models.EmailField('E-mail', blank=True)
    phone = models.CharField('Téléphone', max_length=50, blank=True)
    client = models.ForeignKey('clients.Client', on_delete=models.PROTECT, null=True, blank=True,
                               related_name='product_accounts', verbose_name='Fiche client CGA',
                               help_text='Obligatoire pour les produits facturés par CGA.')
    external_reference = models.CharField('Référence dans le produit', max_length=100, blank=True)

    class Meta:
        ordering = ['name']
        verbose_name = 'Abonné'
        verbose_name_plural = 'Abonnés'
        constraints = [models.UniqueConstraint(fields=['product', 'name'], name='sub_unique_customer',
                                               violation_error_message='Cet abonné existe déjà pour ce produit.')]

    def __str__(self):
        return self.name

    def clean(self):
        if self.product_id and self.product.in_cga_books and not self.client_id:
            raise ValidationError({'client': 'Ce produit est facturé par CGA : choisissez la fiche client.'})


class Plan(Stamped):
    MODELS = [('flat', 'Forfait'), ('per_unit', 'Par unité (utilisateur, élève…)'), ('usage', 'À la consommation'),
              ('one_time', 'Licence en une fois')]
    INTERVALS = [(1, 'Mensuel'), (3, 'Trimestriel'), (6, 'Semestriel'), (12, 'Annuel')]
    product = models.ForeignKey('products.Product', on_delete=models.PROTECT, related_name='plans', verbose_name='Produit')
    name = models.CharField('Nom', max_length=150)
    billing_model = models.CharField('Mode de facturation', max_length=20, choices=MODELS, default='flat')
    price = models.DecimalField('Prix', help_text='Par période, ou par unité selon le mode.', **MONEY)
    currency = models.CharField('Devise', max_length=3, choices=CURRENCIES, default='USD')
    interval_months = models.PositiveSmallIntegerField('Périodicité', choices=INTERVALS, default=1)
    unit_label = models.CharField('Unité', max_length=50, blank=True, help_text='Ex. élève, utilisateur, SMS')
    included_units = models.PositiveIntegerField('Unités incluses', default=0)
    base_fee = models.DecimalField('Part fixe par période', default=ZERO, **MONEY)
    trial_days = models.PositiveSmallIntegerField("Jours d'essai", default=0)
    payment_days = models.PositiveSmallIntegerField('Délai de paiement (jours)', default=15)
    features = models.TextField('Contenu', blank=True, help_text='Une ligne par élément.')
    is_active = models.BooleanField('Proposé', default=True)

    class Meta:
        ordering = ['product', 'price']
        verbose_name = 'Formule'
        verbose_name_plural = 'Formules'
        constraints = [models.UniqueConstraint(fields=['product', 'name'], name='sub_unique_plan',
                                               violation_error_message='Cette formule existe déjà.')]

    def __str__(self):
        return f'{self.product} — {self.name}'

    def clean(self):
        if self.billing_model in ('per_unit', 'usage') and not self.unit_label:
            raise ValidationError({'unit_label': "Nommez l'unité facturée."})


class Subscription(Stamped):
    STATUS = [('draft', 'Brouillon'), ('trial', 'Essai'), ('active', 'Actif'), ('past_due', 'Impayé'),
              ('suspended', 'Suspendu'), ('cancelled', 'Résilié'), ('expired', 'Expiré')]
    LIVE = ('trial', 'active', 'past_due')
    customer = models.ForeignKey(Customer, on_delete=models.PROTECT, related_name='subscriptions', verbose_name='Abonné')
    plan = models.ForeignKey(Plan, on_delete=models.PROTECT, related_name='subscriptions', verbose_name='Formule')
    quantity = models.PositiveIntegerField("Nombre d'unités", default=1, validators=[MinValueValidator(1)])
    unit_price = models.DecimalField('Prix convenu', null=True, blank=True,
                                     help_text='Vide : prix actuel de la formule. Le prix convenu ne change pas ensuite.', **MONEY)
    discount_percent = models.DecimalField('Remise (%)', max_digits=5, decimal_places=2, default=0,
                                           validators=[MinValueValidator(0), MaxValueValidator(100)])
    status = models.CharField('Statut', max_length=20, choices=STATUS, default='draft', editable=False)
    start_date = models.DateField('Début', default=timezone.localdate)
    period_start = models.DateField('Période du', null=True, blank=True, editable=False)
    period_end = models.DateField('Période au', null=True, blank=True, editable=False)
    auto_renew = models.BooleanField('Renouvellement automatique', default=True)
    cancelled_at = models.DateTimeField('Résilié le', null=True, blank=True, editable=False)
    cancel_reason = models.CharField('Motif de résiliation', max_length=255, blank=True, editable=False)

    class Meta:
        ordering = ['-created_at']
        verbose_name = 'Abonnement'
        verbose_name_plural = 'Abonnements'
        indexes = [models.Index(fields=['status', 'period_end'], name='sub_status_period_idx')]

    def __str__(self):
        return f'{self.customer} — {self.plan.name}'

    @property
    def price(self):
        return self.plan.price if self.unit_price is None else self.unit_price

    def amount_for(self, usage=0):
        plan = self.plan
        if plan.billing_model == 'per_unit':
            gross = plan.base_fee + self.price * max(self.quantity - plan.included_units, 0)
        elif plan.billing_model == 'usage':
            gross = plan.base_fee + self.price * max(Decimal(usage) - plan.included_units, ZERO)
        else:
            gross = plan.base_fee + self.price * self.quantity
        return (gross * (100 - self.discount_percent) / 100).quantize(Decimal('0.01'))

    @property
    def monthly_value(self):
        """Contracted recurring revenue per month; usage and one-off fees are excluded."""
        if self.status not in ('active', 'past_due') or self.plan.billing_model == 'one_time':
            return ZERO
        amount = self.amount_for(0) if self.plan.billing_model != 'usage' else (
            self.plan.base_fee * (100 - self.discount_percent) / 100)
        return (amount / self.plan.interval_months).quantize(Decimal('0.01'))

    @property
    def outstanding(self):
        return sum((i.outstanding for i in self.invoices.exclude(status='cancelled')), ZERO)

    def clean(self):
        if self.customer_id and self.plan_id and self.customer.product_id != self.plan.product_id:
            raise ValidationError({'plan': 'Cette formule appartient à un autre produit que celui de l’abonné.'})


class UsageRecord(Stamped):
    subscription = models.ForeignKey(Subscription, on_delete=models.PROTECT, related_name='usage', verbose_name='Abonnement')
    date = models.DateField('Date', default=timezone.localdate)
    quantity = models.DecimalField('Quantité', max_digits=14, decimal_places=2, validators=[MinValueValidator(Decimal('0.01'))])
    note = models.CharField('Commentaire', max_length=200, blank=True)
    billed_in = models.ForeignKey('SubscriptionInvoice', on_delete=models.SET_NULL, null=True, blank=True, editable=False,
                                  related_name='usage', verbose_name='Facturé dans')

    class Meta:
        ordering = ['-date', '-pk']
        verbose_name = 'Consommation'
        verbose_name_plural = 'Consommations'

    def __str__(self):
        return f'{self.quantity} {self.subscription.plan.unit_label}'


class SubscriptionInvoice(Stamped):
    STATUS = [('open', 'À payer'), ('partial', 'Partiellement payée'), ('paid', 'Payée'), ('cancelled', 'Annulée')]
    subscription = models.ForeignKey(Subscription, on_delete=models.PROTECT, related_name='invoices', verbose_name='Abonnement')
    number = models.CharField('Numéro', max_length=40, unique=True, editable=False)
    period_start = models.DateField('Période du')
    period_end = models.DateField('Période au')
    amount = models.DecimalField('Montant', **MONEY)
    currency = models.CharField('Devise', max_length=3, choices=CURRENCIES)
    issued_on = models.DateField('Émise le', default=timezone.localdate)
    due_date = models.DateField('Échéance')
    status = models.CharField('Statut', max_length=20, choices=STATUS, default='open')
    finance_invoice = models.OneToOneField('finance.Invoice', on_delete=models.PROTECT, null=True, blank=True,
                                           related_name='subscription_invoice', verbose_name='Facture CGA')

    class Meta:
        ordering = ['-issued_on', '-pk']
        verbose_name = "Facture d'abonnement"
        verbose_name_plural = "Factures d'abonnement"
        constraints = [models.UniqueConstraint(fields=['subscription', 'period_start'], condition=~models.Q(status='cancelled'),
                                               name='sub_one_invoice_per_period')]

    def __str__(self):
        return self.number

    @property
    def paid(self):
        return self.payments.aggregate(t=Sum('amount'))['t'] or ZERO

    @property
    def outstanding(self):
        return ZERO if self.status == 'cancelled' else max(self.amount - self.paid, ZERO)


class SubscriptionPayment(Stamped):
    METHODS = [('cash', 'Espèces'), ('bank_transfer', 'Virement bancaire'), ('mobile_money', 'Mobile Money'),
               ('check', 'Chèque'), ('card', 'Carte bancaire')]
    invoice = models.ForeignKey(SubscriptionInvoice, on_delete=models.PROTECT, related_name='payments', verbose_name='Facture')
    amount = models.DecimalField('Montant', max_digits=14, decimal_places=2, validators=[MinValueValidator(Decimal('0.01'))])
    method = models.CharField('Mode', max_length=20, choices=METHODS)
    date = models.DateField('Date', default=timezone.localdate)
    reference = models.CharField('Référence', max_length=100, blank=True)
    finance_payment = models.OneToOneField('finance.Payment', on_delete=models.SET_NULL, null=True, blank=True,
                                           related_name='subscription_payment', verbose_name='Paiement CGA')

    class Meta:
        ordering = ['-date', '-pk']
        verbose_name = "Paiement d'abonnement"
        verbose_name_plural = "Paiements d'abonnement"

    def __str__(self):
        return f'{self.amount} {self.invoice.currency} — {self.invoice}'


class SubscriptionEvent(AppendOnlyModel):
    subscription = models.ForeignKey(Subscription, on_delete=models.PROTECT, related_name='events', verbose_name='Abonnement')
    summary = models.CharField('Événement', max_length=255)
    actor = models.ForeignKey(USER, on_delete=models.SET_NULL, null=True, related_name='+', verbose_name='Par')
    created_at = models.DateTimeField('Date', auto_now_add=True)

    class Meta:
        ordering = ['-created_at', '-pk']
        verbose_name = 'Événement'
        verbose_name_plural = 'Historique des abonnements'

    def __str__(self):
        return self.summary
