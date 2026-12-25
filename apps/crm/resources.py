from django import forms
from django.utils import timezone

from apps.erp.resource import Action, Child, Resource, register, register_module
from apps.clients.models import Client, ClientDocument

from . import services
from .models import ContactPerson, Contract, FollowUp, Interaction, Lead, Opportunity, Organization, Partnership, Proposal

register_module('crm', 'Relation client', 'fa-handshake', 35)
REASON = lambda o: {'reason': forms.CharField(label='Motif', max_length=255)}


class Base(Resource):
    module = 'crm'


@register
class LeadResource(Base):
    model, slug, noun, icon = Lead, 'leads', 'lead', 'fa-user-plus'
    list_display = ('name', 'company', 'interest', 'source', 'status', 'owner', 'created_at')
    list_filter = ('status', 'source', 'owner', 'product')
    search_fields = ('name', 'company', 'email', 'interest')
    select_related = ('owner', 'product')
    date_field = 'created_at'
    board_field = 'status'
    fields = ('name', 'company', 'email', 'phone', 'interest', 'source', 'status', 'owner', 'product', 'lost_reason', 'message')
    children = (Child(('crm', 'interactions'), 'lead'), Child(('crm', 'follow-ups'), 'lead'))
    actions = (Action('convert', 'Convertir en opportunité', services.convert_lead, 'update', lambda l: l.status not in ('converted', 'lost'),
                      fields=lambda l: {'title': forms.CharField(label='Intitulé', max_length=200, initial=l.interest or l.name),
                                        'amount': forms.DecimalField(label='Montant estimé (USD)', min_value=0, initial=0, decimal_places=2),
                                        'expected_close': forms.DateField(label='Signature prévue', required=False)}, style='primary', icon='fa-arrow-right'),
               Action('lose', 'Classer perdu', services.lose_lead, 'update', lambda l: l.status not in ('converted', 'lost'), fields=REASON, icon='fa-xmark'))


@register
class OpportunityResource(Base):
    model, slug, noun, icon = Opportunity, 'opportunities', 'opportunity', 'fa-filter-circle-dollar'
    list_display = ('title', ('Interlocuteur', 'party'), 'stage', 'amount', 'currency', ('Pondéré', 'weighted'), 'expected_close', 'owner')
    list_filter = ('stage', 'owner')
    search_fields = ('title', 'client__name', 'organization__name', 'lead__name')
    select_related = ('client', 'organization', 'lead', 'owner')
    date_field = calendar_field = 'expected_close'
    board_field = 'stage'
    fields = ('title', 'client', 'organization', 'lead', 'stage', 'amount', 'currency', 'probability', 'expected_close', 'owner', 'lost_reason', 'description')
    detail_fields = (*fields[:7], ('Probabilité (%)', 'chance'), ('Pondéré', 'weighted'), *fields[8:11], 'closed_on', 'description')
    children = (Child(('crm', 'proposals'), 'opportunity'), Child(('crm', 'interactions'), 'opportunity'),
                Child(('crm', 'follow-ups'), 'opportunity'), Child(('crm', 'contracts'), 'opportunity'))
    actions = (Action('win', 'Gagnée', services.win, 'update', lambda o: o.stage not in ('won', 'lost'), style='primary', icon='fa-trophy'),
               Action('lose', 'Perdue', services.lose, 'update', lambda o: o.stage not in ('won', 'lost'), fields=REASON, style='danger', icon='fa-xmark'))

    def before_save(self, obj, user, creating):
        if obj.stage == 'won' and not obj.closed_on:
            services.win(obj, user)
        elif obj.stage != 'won':
            obj.closed_on = (obj.closed_on or timezone.localdate()) if obj.stage == 'lost' else None

    def move(self, obj, value, user):
        services.move_opportunity(obj, value, user)


@register
class OrganizationResource(Base):
    model, slug, noun, icon = Organization, 'organizations', 'organization', 'fa-building'
    list_display = ('name', 'industry', 'city', 'country', 'client', 'owner')
    list_filter = ('owner',)
    search_fields = ('name', 'industry', 'city')
    select_related = ('client', 'owner')
    fields = ('name', 'industry', 'website', 'city', 'country', 'client', 'owner', 'notes')
    children = (Child(('crm', 'contacts'), 'organization'), Child(('crm', 'opportunities'), 'organization'),
                Child(('crm', 'interactions'), 'organization'), Child(('crm', 'partnerships'), 'organization'))


@register
class ContactResource(Base):
    model, slug, noun, icon = ContactPerson, 'contacts', 'contact', 'fa-address-book'
    list_display = ('full_name', 'role', 'organization', 'client', 'email', 'phone', 'is_primary')
    search_fields = ('full_name', 'email', 'organization__name', 'client__name')
    select_related = ('organization', 'client')
    fields = ('full_name', 'role', 'organization', 'client', 'email', 'phone', 'is_primary')


@register
class ClientResource(Base):
    """360° view of a client; the record itself is edited in its existing screen."""
    model, slug, noun, icon = Client, 'clients', 'client', 'fa-users'
    list_display = ('name', 'client_type', 'industry', 'city', 'status', 'assigned_to')
    list_filter = ('status', 'client_type', 'industry', 'assigned_to')
    search_fields = ('name', 'email', 'customer_code')
    select_related = ('assigned_to',)
    fields = ('name', 'client_type', 'industry', 'source', 'tax_identification_number', 'email', 'phone', 'contact_person', 'contact_position',
              'website', 'city', 'country', 'assigned_to', 'status', 'address', 'notes')
    detail_fields = ('customer_code', *fields)
    can_delete = False
    children = (Child(('crm', 'contacts'), 'client'), Child(('crm', 'opportunities'), 'client'), Child(('crm', 'contracts'), 'client'),
                Child(('crm', 'interactions'), 'client'), Child(('crm', 'follow-ups'), 'client'), Child(('crm', 'client-documents'), 'client'),
                Child(('projects', 'projects'), 'client'))


@register
class ClientDocumentResource(Base):
    model, slug, noun, icon = ClientDocument, 'client-documents', 'client_document', 'fa-folder-open'
    fields = ('client', 'title', 'document')
    list_display = ('title', 'client', 'document', 'uploaded_at')
    search_fields = ('title', 'client__name')
    select_related = ('client',)
    in_menu = False


@register
class InteractionResource(Base):
    model, slug, noun, icon = Interaction, 'interactions', 'interaction', 'fa-comments'
    list_display = ('subject', 'kind', 'status', 'occurred_at', 'client', 'organization', 'lead', 'created_by')
    list_filter = ('kind', 'status')
    search_fields = ('subject', 'summary', 'client__name', 'organization__name', 'lead__name')
    select_related = ('client', 'organization', 'lead', 'created_by')
    date_field = calendar_field = 'occurred_at'
    fields = ('kind', 'status', 'subject', 'occurred_at', 'location', 'client', 'organization', 'lead', 'opportunity', 'summary')


@register
class FollowUpResource(Base):
    model, slug, noun, icon = FollowUp, 'follow-ups', 'follow_up', 'fa-bell'
    list_display = ('subject', 'due_date', 'assignee', 'status', 'client', 'lead', 'opportunity')
    list_filter = ('status', 'assignee')
    search_fields = ('subject', 'client__name', 'lead__name')
    select_related = ('assignee', 'client', 'lead', 'opportunity')
    date_field = calendar_field = 'due_date'
    fields = ('subject', 'due_date', 'assignee', 'status', 'client', 'lead', 'opportunity', 'notes')
    actions = (Action('done', 'Marquer comme faite', services.finish_follow_up, 'update', lambda f: f.status == 'todo', style='primary', icon='fa-check'),)

    def before_save(self, obj, user, creating):
        obj.assignee = obj.assignee or user


@register
class ProposalResource(Base):
    model, slug, noun, icon = Proposal, 'proposals', 'proposal', 'fa-file-signature'
    list_display = ('title', 'opportunity', 'amount', 'currency', 'valid_until', 'status')
    list_filter = ('status',)
    search_fields = ('title', 'opportunity__title')
    select_related = ('opportunity',)
    date_field = calendar_field = 'valid_until'
    fields = ('opportunity', 'title', 'amount', 'currency', 'valid_until', 'proforma', 'document')
    detail_fields = (*fields, 'status', 'sent_on', 'answered_on')
    actions = (Action('send', 'Marquer comme envoyée', services.send_proposal, 'update', lambda p: p.status == 'draft', style='primary', icon='fa-paper-plane'),
               Action('accept', 'Acceptée', lambda p, u: services.answer_proposal(p, u, True), 'update', lambda p: p.status == 'sent', style='primary', icon='fa-check'),
               Action('refuse', 'Refusée', lambda p, u: services.answer_proposal(p, u, False), 'update', lambda p: p.status == 'sent', icon='fa-xmark'))

    def is_locked(self, obj):
        return obj.status != 'draft'


@register
class ContractResource(Base):
    model, slug, noun, icon = Contract, 'contracts', 'contract', 'fa-file-contract'
    list_display = ('reference', 'title', 'client', 'value', 'currency', 'start_date', 'end_date', 'status')
    list_filter = ('status', 'client')
    search_fields = ('reference', 'title', 'client__name')
    select_related = ('client',)
    date_field = calendar_field = 'end_date'
    fields = ('client', 'reference', 'title', 'value', 'currency', 'start_date', 'end_date', 'opportunity', 'project', 'document', 'notes')
    detail_fields = ('status', 'signed_on', *fields)
    actions = (Action('activate', 'Mettre en vigueur', services.activate_contract, 'approve', lambda c: c.status == 'draft',
                      fields=lambda c: {'signed_on': forms.DateField(label='Signé le', initial=timezone.localdate)}, style='primary', icon='fa-check'),
               Action('terminate', 'Résilier', services.terminate_contract, 'approve', lambda c: c.status == 'active', fields=REASON, style='danger', icon='fa-ban'))

    def is_locked(self, obj):
        return obj.status != 'draft'


@register
class PartnershipResource(Base):
    model, slug, noun, icon = Partnership, 'partnerships', 'partnership', 'fa-people-arrows'
    list_display = ('title', 'organization', 'kind', 'status', 'start_date', 'end_date', 'owner')
    list_filter = ('kind', 'status')
    search_fields = ('title', 'organization__name')
    select_related = ('organization', 'owner')
    date_field = 'end_date'
    fields = ('organization', 'kind', 'title', 'status', 'start_date', 'end_date', 'owner', 'document', 'description')
