from django import forms
from django.core.exceptions import ValidationError
from django.utils import timezone

from apps.erp.resource import Action, Child, Inline, Resource, register, register_module

from . import services
from .models import (
    Account, Budget, BudgetLine, ExchangeRate, FinancialApproval, JournalEntry, JournalLine, PayrollRun, Payslip,
    Period, Supplier, SupplierBill, SupplierPayment, TreasuryAccount,
)

register_module('accounting', 'Comptabilité', 'fa-calculator', 40, links=[
    ('États financiers', 'reporting:index', 'fa-file-lines', 'reporting.view_finance')])


def note(required=False, label='Commentaire'):
    return lambda obj: {'note': forms.CharField(label=label, max_length=255, required=required)}


def review(approve, reject, verb='Approuver', state='pending'):
    waiting = lambda o: o.status == state
    return (Action('approve', verb, approve, 'approve', waiting, fields=note(), style='primary', icon='fa-check'),
            Action('reject', 'Refuser', reject, 'reject', waiting, fields=note(True, 'Motif'), style='danger',
                   icon='fa-xmark'))


SUBMIT = Action('submit', 'Soumettre', services.submit, 'update', lambda o: o.status == 'draft', style='primary',
                icon='fa-paper-plane')


def treasury_fields(currency, amount=None):
    fields = {'treasury': forms.ModelChoiceField(TreasuryAccount.objects.filter(currency=currency, is_active=True),
                                                 label='Payé depuis'),
              'date': forms.DateField(label='Date', initial=timezone.localdate)}
    if amount is not None:
        fields['amount'] = forms.DecimalField(label=f'Montant ({currency})', initial=amount, min_value=0, decimal_places=2)
        fields['reference'] = forms.CharField(label='Référence', max_length=100, required=False)
    return fields


class Base(Resource):
    module = 'accounting'
    sensitive_module = True


class Drafted(Base):
    def is_locked(self, obj):
        return obj.status != 'draft'


@register
class EntryResource(Drafted):
    model, slug, noun, icon = JournalEntry, 'entries', 'entry', 'fa-book-open'
    list_display = ('number', 'date', 'journal', 'description', 'currency', ('Total', 'total'), 'status')
    list_filter = ('status', 'journal', 'currency')
    search_fields = ('number', 'description', 'reference')
    date_field = 'date'
    fields = ('journal', 'date', 'description', 'reference', 'currency')
    detail_fields = ('number', 'status', 'journal', 'date', 'description', 'reference', 'currency', 'exchange_rate',
                     ('Document', 'source'), 'reversal_of', 'posted_by', 'posted_at', 'created_by')
    inline = Inline(JournalLine, 'entry', ('account', 'label', 'debit', 'credit', 'project', 'department'), "Lignes de l'écriture")
    children = (Child(('accounting', 'lines'), 'entry'),)
    help_text = 'Le total des débits doit égaler le total des crédits. Une écriture validée ne change plus : elle s’extourne.'
    actions = (SUBMIT, *review(services.approve_entry, services.send_back, 'Valider'),
               Action('reverse', 'Extourner', services.reverse_action, 'approve',
                      lambda e: e.status == 'posted' and not e.source_event and not e.reversal_of_id,
                      fields=lambda e: {'reason': forms.CharField(label='Motif', max_length=200),
                                        'on': forms.DateField(label="Date de l'extourne", initial=timezone.localdate)},
                      style='danger', icon='fa-rotate-left'))


@register
class LineResource(Base):
    model, slug, noun, icon = JournalLine, 'lines', 'entry', 'fa-list'
    list_display = ('account', 'entry', 'label', 'debit', 'credit', 'base_debit', 'base_credit', 'project', 'department')
    list_filter = ('account', 'project', 'department')
    search_fields = ('label', 'account__code', 'account__name', 'entry__number')
    select_related = ('account', 'entry', 'project', 'department')
    detail_fields = list_display
    in_menu = can_create = can_update = can_delete = False


@register
class AccountResource(Base):
    model, slug, noun, icon = Account, 'accounts', 'account', 'fa-sitemap'
    list_display = ('code', 'name', 'account_type', ('Solde (USD)', 'balance'), 'is_active')
    list_filter = ('account_type', 'is_active')
    search_fields = ('code', 'name')
    fields = ('code', 'name', 'account_type', 'parent', 'is_active', 'description')
    can_delete = False
    help_text = 'Un compte ne se supprime pas : désactivez-le.'


@register
class PeriodResource(Base):
    model, slug, noun, icon = Period, 'periods', 'period', 'fa-calendar-check'
    list_display = ('name', 'start_date', 'end_date', 'status', 'closed_by', 'closed_at')
    fields = ('name', 'start_date', 'end_date')
    detail_fields = list_display
    actions = (
        Action('close', 'Clôturer', services.close_period, 'approve', lambda p: p.status == 'open', style='primary',
               icon='fa-lock', confirm='Plus aucune écriture ne pourra être passée dans cette période.'),
        Action('reopen', 'Rouvrir', services.reopen_period, 'approve', lambda p: p.status == 'closed',
               fields=lambda p: {'reason': forms.CharField(label='Motif', max_length=255)}, icon='fa-lock-open'),
    )

    def is_locked(self, obj):
        return obj.status == 'closed'


@register
class RateResource(Base):
    model, slug, noun, icon = ExchangeRate, 'exchange-rates', 'exchange_rate', 'fa-arrow-right-arrow-left'
    list_display = ('currency', 'rate', 'valid_from', 'source', 'created_by')
    fields = ('currency', 'rate', 'valid_from', 'source')
    help_text = 'Chaque écriture garde le taux appliqué le jour de sa validation.'

    def is_locked(self, obj):
        """A rate already used explains posted amounts: add a new one instead."""
        return JournalEntry.objects.filter(currency=obj.currency, status__in=JournalEntry.LEDGER,
                                           date__gte=obj.valid_from).exists()


@register
class TreasuryResource(Base):
    model, slug, noun, icon = TreasuryAccount, 'treasury', 'treasury', 'fa-vault'
    list_display = ('name', 'kind', 'currency', 'account', ('Solde', 'balance_label'), 'is_active')
    list_filter = ('kind', 'currency')
    fields = ('name', 'kind', 'currency', 'account', 'bank_name', 'account_number', 'is_active')
    detail_fields = fields + (('Solde', 'balance_label'),)
    can_delete = False
    help_text = 'Donnez à chaque caisse ou banque son propre compte comptable pour suivre son solde séparément.'


@register
class BudgetResource(Drafted):
    model, slug, noun, icon = Budget, 'budgets', 'budget', 'fa-bullseye'
    list_display = ('name', 'project', 'department', 'start_date', 'end_date', ('Prévu', 'planned'), ('Réalisé', 'spent'),
                    ('Consommé', 'consumption_label'), 'status')
    list_filter = ('status', 'department')
    search_fields = ('name', 'project__name')
    select_related = ('project', 'department')
    fields = ('name', 'project', 'department', 'start_date', 'end_date', 'notes')
    detail_fields = ('status', *fields[:-1], ('Prévu (USD)', 'planned'), ('Réalisé (USD)', 'spent'),
                     ('Consommé', 'consumption_label'), 'approved_by', 'notes')
    inline = Inline(BudgetLine, 'budget', ('account', 'amount'), 'Lignes budgétaires')
    children = (Child(('accounting', 'budget-lines'), 'budget'),)
    actions = (SUBMIT, *review(services.approve_budget, services.send_back),
               Action('close', 'Clore', services.close_budget, 'approve', lambda b: b.status == 'approved', icon='fa-box-archive'))


@register
class BudgetLineResource(Base):
    model, slug, noun, icon = BudgetLine, 'budget-lines', 'budget', 'fa-list'
    list_display = ('account', 'budget', 'amount', ('Réalisé', 'actual'), ('Disponible', 'remaining'))
    select_related = ('account', 'budget')
    detail_fields = list_display
    in_menu = can_create = can_update = can_delete = False


@register
class SupplierResource(Base):
    model, slug, noun, icon = Supplier, 'suppliers', 'supplier', 'fa-truck'
    list_display = ('name', 'email', 'phone', 'tax_number', 'is_active')
    search_fields = ('name', 'email')
    fields = ('name', 'email', 'phone', 'tax_number', 'address', 'is_active')
    children = (Child(('accounting', 'bills'), 'supplier'),)


@register
class BillResource(Drafted):
    model, slug, noun, icon = SupplierBill, 'bills', 'bill', 'fa-file-invoice-dollar'
    list_display = ('bill_number', 'supplier', 'description', 'amount', 'currency', ('Reste dû', 'outstanding'), 'due_date', 'status')
    list_filter = ('status', 'supplier', 'currency')
    search_fields = ('bill_number', 'supplier__name', 'description')
    select_related = ('supplier',)
    date_field = calendar_field = 'due_date'
    fields = ('supplier', 'bill_number', 'description', 'expense_account', 'amount', 'currency', 'bill_date', 'due_date',
              'project', 'department', 'document')
    detail_fields = ('status', *fields, ('Reste dû', 'outstanding'), 'approved_by')
    children = (Child(('accounting', 'supplier-payments'), 'bill'),)
    actions = (SUBMIT, *review(services.approve_bill, services.reject_bill),
               Action('pay', 'Payer', services.pay_bill, 'create', lambda b: b.status in ('approved', 'partial'),
                      fields=lambda b: treasury_fields(b.currency, b.outstanding), style='primary', icon='fa-money-bill-wave'))


@register
class SupplierPaymentResource(Base):
    model, slug, noun, icon = SupplierPayment, 'supplier-payments', 'bill', 'fa-money-bill-wave'
    list_display = ('date', 'bill', 'amount', 'treasury', 'reference', 'created_by')
    list_filter = ('treasury',)
    search_fields = ('bill__bill_number', 'bill__supplier__name', 'reference')
    select_related = ('bill__supplier', 'treasury')
    date_field = 'date'
    detail_fields = list_display
    can_create = can_update = can_delete = False
    help_text = 'Enregistrez un paiement depuis la facture fournisseur.'


@register
class PayrollResource(Drafted):
    model, slug, noun, icon = PayrollRun, 'payroll', 'payroll', 'fa-money-check-dollar'
    list_display = ('month', 'currency', ('Brut', 'gross'), ('Net', 'net'), 'status', 'paid_on')
    list_filter = ('status', 'currency')
    fields = ('month', 'currency')
    detail_fields = ('month', 'currency', 'status', ('Brut', 'gross'), ('Net à payer', 'net'), 'approved_by', 'paid_from', 'paid_on')
    children = (Child(('accounting', 'payslips'), 'payroll', can_add=lambda p: p.status == 'draft'),)
    help_text = ('Les cotisations et impôts se saisissent sur chaque bulletin : leurs taux légaux doivent être confirmés '
                 'par votre comptable.')
    actions = (
        Action('generate', 'Générer les bulletins', services.generate_payslips, 'update', lambda p: p.status == 'draft',
               icon='fa-wand-magic-sparkles'), SUBMIT, *review(services.approve_payroll, services.send_back),
        Action('pay', 'Payer', services.pay_payroll, 'approve', lambda p: p.status == 'approved',
               fields=lambda p: treasury_fields(p.currency), style='primary', icon='fa-money-bill-wave'),
    )


@register
class PayslipResource(Base):
    model, slug, noun, icon = Payslip, 'payslips', 'payroll', 'fa-receipt'
    list_display = ('employee', 'payroll', 'base_salary', 'bonuses', 'social', 'tax', 'other_deductions', ('Net', 'net'))
    list_filter = ('payroll',)
    search_fields = ('employee__first_name', 'employee__last_name')
    select_related = ('employee', 'payroll')
    fields = ('payroll', 'employee', 'base_salary', 'bonuses', 'social', 'tax', 'other_deductions')
    detail_fields = (*fields, ('Net à payer', 'net'))

    def is_locked(self, obj):
        return obj.payroll.status != 'draft'

    def before_save(self, obj, user, creating):
        if obj.payroll.status != 'draft':
            raise ValidationError('Cette paie est déjà soumise.')


@register
class ApprovalResource(Base):
    model, slug, noun, icon = FinancialApproval, 'approvals', 'approval', 'fa-stamp'
    list_display = ('decided_at', 'target_label', 'decision', 'amount', 'currency', 'decided_by', 'note')
    list_filter = ('decision', 'decided_by')
    search_fields = ('target_label', 'note')
    detail_fields = list_display
    can_create = can_update = can_delete = False
