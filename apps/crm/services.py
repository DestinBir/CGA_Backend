from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from apps.clients.models import Client

from .models import Contract, Lead, Opportunity, Organization


@transaction.atomic
def convert_lead(lead, user, title, amount, expected_close=None):
    if hasattr(lead, 'opportunity'):
        raise ValidationError('Ce prospect est déjà converti.')
    organization = Organization.objects.get_or_create(name=lead.company, defaults={'owner': user, 'created_by': user})[0] if lead.company else None
    opportunity = Opportunity.objects.create(title=title, lead=lead, organization=organization, amount=amount, expected_close=expected_close,
                                             client=getattr(organization, 'client', None), owner=lead.owner or user, description=lead.message, created_by=user)
    lead.status = 'converted'
    lead.save()
    return f'Opportunité « {opportunity} » créée.'


def lose_lead(lead, user, reason):
    lead.status, lead.lost_reason = 'lost', reason
    lead.save()
    return 'Prospect classé perdu.'


def move_opportunity(opportunity, stage, user):
    if stage == 'won':
        win(opportunity, user)
    elif stage == 'lost' and not opportunity.lost_reason:
        raise ValidationError('Ouvrez l’opportunité et utilisez « Perdue » pour indiquer le motif.')
    else:
        opportunity.stage = stage
        opportunity.closed_on = timezone.localdate() if stage == 'lost' else None
        opportunity.save()


@transaction.atomic
def win(opportunity, user):
    """A won deal needs a client record: reuse it or create it from what we know."""
    if opportunity.client_id is None:
        organization, lead = opportunity.organization, opportunity.lead
        client = getattr(organization, 'client', None)
        if client is None:
            person = organization.contacts.order_by('-is_primary').first() if organization else None
            email = (person and person.email) or (lead and lead.email) or ''
            phone = (person and person.phone) or (lead and lead.phone) or ''
            if not email:
                raise ValidationError('Ajoutez l’e-mail d’un contact avant de conclure : la fiche client en a besoin.')
            client = Client.objects.create(
                name=organization.name if organization else lead.name, email=email, phone=phone[:20],
                contact_person=(person and person.full_name) or (lead and lead.name) or '', status='active',
                client_type='company' if organization else 'individual', created_by=user, assigned_to=opportunity.owner)
            if organization:
                organization.client = client
                organization.save()
        opportunity.client = client
    Client.objects.filter(pk=opportunity.client_id, status='prospect').update(status='active')
    opportunity.stage, opportunity.closed_on = 'won', timezone.localdate()
    opportunity.save()
    return 'Opportunité gagnée.'


def lose(opportunity, user, reason):
    opportunity.stage, opportunity.lost_reason, opportunity.closed_on = 'lost', reason, timezone.localdate()
    opportunity.save()
    return 'Opportunité classée perdue.'


def send_proposal(proposal, user):
    proposal.status, proposal.sent_on = 'sent', timezone.localdate()
    proposal.save()
    if proposal.opportunity.stage in ('qualification', 'needs'):
        move_opportunity(proposal.opportunity, 'proposal', user)
    return 'Proposition marquée comme envoyée.'


def answer_proposal(proposal, user, accepted):
    proposal.status, proposal.answered_on = ('accepted' if accepted else 'rejected'), timezone.localdate()
    proposal.save()
    if accepted and proposal.opportunity.stage not in ('won', 'lost'):
        proposal.opportunity.amount, proposal.opportunity.currency = proposal.amount, proposal.currency
        move_opportunity(proposal.opportunity, 'negotiation', user)
    return 'Réponse enregistrée.'


def activate_contract(contract, user, signed_on):
    if signed_on > timezone.localdate():
        raise ValidationError('La signature ne peut pas être future.')
    contract.status, contract.signed_on = 'active', signed_on
    contract.save()
    return 'Contrat en vigueur.'


def terminate_contract(contract, user, reason):
    contract.status = 'terminated'
    contract.notes = f'{contract.notes}\n\nRésilié le {timezone.localdate():%d/%m/%Y} : {reason}'.strip()
    contract.save()
    return 'Contrat résilié.'


def expire():
    today = timezone.localdate()
    from .models import Proposal
    return (Contract.objects.filter(status='active', end_date__lt=today).update(status='expired')
            + Proposal.objects.filter(status='sent', valid_until__lt=today).update(status='expired'))


def finish_follow_up(item, user):
    item.status = 'done'
    item.save()
    return 'Relance terminée.'


def lead_from_contact(contact):
    return Lead.objects.get_or_create(contact_request=contact, defaults={
        'name': contact.name, 'email': contact.email, 'phone': contact.phone, 'interest': contact.subject[:300],
        'message': contact.message, 'source': 'website', 'owner': contact.assigned_to})[0]


def lead_from_quote(quote):
    return Lead.objects.get_or_create(quote_request=quote, defaults={
        'name': quote.contact_name, 'company': quote.company_name[:200], 'email': quote.email, 'phone': quote.phone,
        'interest': quote.project_title[:300], 'message': quote.project_description, 'source': 'quote', 'owner': quote.assigned_to})[0]
