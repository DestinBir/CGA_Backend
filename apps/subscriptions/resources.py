from django import forms
from django.core.exceptions import ValidationError
from django.utils import timezone

from apps.erp.resource import Action, Child, Resource, register, register_module

from . import services
from .models import Customer, Plan, Subscription, SubscriptionEvent, SubscriptionInvoice, SubscriptionPayment, UsageRecord

register_module('subscriptions', 'Abonnements', 'fa-repeat', 55)


class Base(Resource):
    module = 'subscriptions'


def reason_field(obj):
    return {'reason': forms.CharField(label='Motif', max_length=255)}


@register
class SubscriptionResource(Base):
    model, slug, noun, icon = Subscription, 'subscriptions', 'subscription', 'fa-repeat'
    list_display = ('customer', 'plan', 'quantity', 'status', ('Valeur mensuelle', 'monthly_value'), 'period_end', 'auto_renew')
    list_filter = ('status', 'plan')
    search_fields = ('customer__name', 'plan__name', 'plan__product__name')
    select_related = ('customer', 'plan__product')
    date_field = calendar_field = 'period_end'
    fields = ('customer', 'plan', 'quantity', 'unit_price', 'discount_percent', 'start_date', 'auto_renew')
    detail_fields = ('customer', 'plan', 'status', 'quantity', 'unit_price', 'discount_percent', 'start_date', 'period_start',
                     'period_end', 'auto_renew', ('Valeur mensuelle', 'monthly_value'), ('Reste dû', 'outstanding'),
                     'cancelled_at', 'cancel_reason')
    children = (Child(('subscriptions', 'invoices'), 'subscription'), Child(('subscriptions', 'usage'), 'subscription',
                can_add=lambda s: s.plan.billing_model == 'usage'), Child(('subscriptions', 'history'), 'subscription'))
    actions = (
        Action('activate', 'Activer', services.activate, 'manage', lambda s: s.status in ('draft', 'trial'), style='primary', icon='fa-play'),
        Action('renew', 'Renouveler maintenant', services.renew, 'manage',
               lambda s: s.status in ('active', 'past_due') and s.plan.billing_model != 'one_time', icon='fa-rotate',
               confirm="La période suivante sera ouverte et facturée dès aujourd'hui."),
        Action('change', 'Changer de formule', services.change_plan, 'manage', lambda s: s.status in Subscription.LIVE,
               fields=lambda s: {'plan': forms.ModelChoiceField(Plan.objects.filter(product=s.plan.product, is_active=True), label='Formule', initial=s.plan_id),
                                 'quantity': forms.IntegerField(label="Nombre d'unités", min_value=1, initial=s.quantity),
                                 'unit_price': forms.DecimalField(label='Prix convenu', required=False, min_value=0, decimal_places=2)},
               icon='fa-arrow-right-arrow-left'),
        Action('suspend', 'Suspendre', services.suspend, 'manage', lambda s: s.status in Subscription.LIVE, fields=reason_field, icon='fa-pause'),
        Action('resume', 'Reprendre', services.resume, 'manage', lambda s: s.status == 'suspended', style='primary', icon='fa-play'),
        Action('cancel', 'Résilier', services.cancel, 'manage', lambda s: s.status not in ('cancelled', 'expired') and not s.cancelled_at,
               fields=lambda s: {**reason_field(s), 'immediately': forms.BooleanField(label='Résilier immédiatement', required=False,
                                 help_text='Sinon, à la fin de la période en cours.')}, style='danger', icon='fa-ban'),
    )

    def is_locked(self, obj):
        return obj.status != 'draft'


@register
class CustomerResource(Base):
    model, slug, noun, icon = Customer, 'customers', 'customer', 'fa-user-tag'
    list_display = ('name', 'product', 'email', 'phone', 'client')
    list_filter = ('product',)
    search_fields = ('name', 'email', 'external_reference')
    select_related = ('product', 'client')
    fields = ('product', 'name', 'email', 'phone', 'client', 'external_reference')
    children = (Child(('subscriptions', 'subscriptions'), 'customer'),)


@register
class PlanResource(Base):
    model, slug, noun, icon = Plan, 'plans', 'plan', 'fa-tags'
    list_display = ('name', 'product', 'billing_model', 'price', 'currency', 'interval_months', 'is_active')
    list_filter = ('product', 'billing_model', 'is_active')
    search_fields = ('name', 'product__name')
    select_related = ('product',)
    fields = ('product', 'name', 'billing_model', 'price', 'currency', 'interval_months', 'unit_label', 'included_units',
              'base_fee', 'trial_days', 'payment_days', 'is_active', 'features')
    help_text = 'Un nouveau prix ne touche que les prochains abonnements : les prix convenus restent.'


@register
class InvoiceResource(Base):
    model, slug, noun, icon = SubscriptionInvoice, 'invoices', 'invoice', 'fa-file-invoice'
    list_display = ('number', 'subscription', 'period_start', 'period_end', 'amount', 'currency', ('Reste dû', 'outstanding'), 'due_date', 'status')
    list_filter = ('status', 'currency')
    search_fields = ('number', 'subscription__customer__name')
    select_related = ('subscription__customer', 'subscription__plan')
    date_field = calendar_field = 'due_date'
    detail_fields = list_display + ('issued_on', 'finance_invoice')
    children = (Child(('subscriptions', 'payments'), 'invoice'),)
    can_create = can_update = can_delete = False
    actions = (
        Action('pay', 'Enregistrer un paiement', services.record_payment, 'manage', lambda i: i.status in ('open', 'partial'),
               fields=lambda i: {'amount': forms.DecimalField(label=f'Montant ({i.currency})', initial=i.outstanding, min_value=0, decimal_places=2),
                                 'method': forms.ChoiceField(label='Mode', choices=SubscriptionPayment.METHODS),
                                 'date': forms.DateField(label='Date', initial=timezone.localdate),
                                 'reference': forms.CharField(label='Référence', max_length=100, required=False)},
               style='primary', icon='fa-money-bill-wave'),
        Action('cancel', 'Annuler', services.cancel_invoice, 'manage', lambda i: i.status == 'open', fields=reason_field, style='danger', icon='fa-ban'),
    )


@register
class PaymentResource(Base):
    model, slug, noun, icon = SubscriptionPayment, 'payments', 'invoice', 'fa-money-bill-wave'
    list_display = ('date', 'invoice', 'amount', 'method', 'reference', 'created_by')
    list_filter = ('method',)
    search_fields = ('reference', 'invoice__number', 'invoice__subscription__customer__name')
    select_related = ('invoice', 'created_by')
    date_field = 'date'
    detail_fields = list_display
    can_create = can_update = can_delete = False


@register
class UsageResource(Base):
    model, slug, noun, icon = UsageRecord, 'usage', 'usage', 'fa-gauge'
    list_display = ('date', 'subscription', 'quantity', 'note', 'billed_in')
    search_fields = ('subscription__customer__name', 'note')
    select_related = ('subscription__customer', 'subscription__plan', 'billed_in')
    date_field = 'date'
    fields = ('subscription', 'date', 'quantity', 'note')

    def is_locked(self, obj):
        return obj.billed_in_id is not None

    def before_save(self, obj, user, creating):
        if obj.subscription.plan.billing_model != 'usage':
            raise ValidationError({'subscription': 'Cette formule n’est pas facturée à la consommation.'})


@register
class HistoryResource(Base):
    model, slug, noun, icon = SubscriptionEvent, 'history', 'subscription', 'fa-timeline'
    list_display = ('summary', 'subscription', 'actor', 'created_at')
    select_related = ('subscription__customer', 'subscription__plan', 'actor')
    search_fields = ('summary', 'subscription__customer__name')
    date_field = 'created_at'
    detail_fields = list_display
    in_menu = can_create = can_update = can_delete = False
