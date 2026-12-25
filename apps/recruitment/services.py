from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.urls import reverse
from django.utils import timezone

from apps.access import audit
from apps.notifications.models import Category
from apps.notifications.services import notify, users_allowed

from .models import Candidacy, Interview, JobOffer, Stage, StageHistory

S = Stage
# Forward moves only; services below perform the stages that need more than a click.
TRANSITIONS = {
    S.SUBMITTED: {S.REVIEW, S.SHORTLISTED, S.REJECTED, S.WITHDRAWN},
    S.REVIEW: {S.SHORTLISTED, S.REJECTED, S.WITHDRAWN},
    S.SHORTLISTED: {S.REVIEW, S.INTERVIEW_SCHEDULED, S.SELECTED, S.REJECTED, S.WITHDRAWN},
    S.INTERVIEW_SCHEDULED: {S.SHORTLISTED, S.INTERVIEWED, S.REJECTED, S.WITHDRAWN},
    S.INTERVIEWED: {S.INTERVIEW_SCHEDULED, S.SELECTED, S.REJECTED, S.WITHDRAWN},
    S.SELECTED: {S.OFFER_SENT, S.REJECTED, S.WITHDRAWN},
    S.OFFER_SENT: {S.SELECTED, S.ACCEPTED, S.REJECTED, S.WITHDRAWN},
    S.ACCEPTED: set(), S.REJECTED: {S.REVIEW}, S.WITHDRAWN: {S.REVIEW},
}
# The public site and older dashboard pages keep using JobApplication.status.
TO_LEGACY = {S.SUBMITTED: 'new', S.REVIEW: 'screening', S.SHORTLISTED: 'screening',
             S.INTERVIEW_SCHEDULED: 'interview', S.INTERVIEWED: 'interview', S.SELECTED: 'interview',
             S.OFFER_SENT: 'interview', S.ACCEPTED: 'accepted', S.REJECTED: 'rejected', S.WITHDRAWN: 'archived'}
FROM_LEGACY = {'new': S.SUBMITTED, 'screening': S.REVIEW, 'interview': S.INTERVIEW_SCHEDULED, 'accepted': S.ACCEPTED,
               'rejected': S.REJECTED, 'archived': S.WITHDRAWN}


def ensure_candidacy(application):
    """Follow every job application; idempotent, used by the signal and the backfill."""
    from apps.website.models import JobListing

    if application.application_type != 'job':
        return None
    listing = JobListing.objects.filter(title=application.desired_position).order_by('-published_at').first()
    candidacy, created = Candidacy.objects.get_or_create(application=application, defaults={
        'listing': listing, 'recruiter': application.assigned_to, 'stage': FROM_LEGACY[application.status]})
    if created:
        StageHistory.objects.create(candidacy=candidacy, to_stage=candidacy.stage, note='Candidature reçue')
    elif TO_LEGACY[candidacy.stage] != application.status:
        previous, candidacy.stage = candidacy.stage, FROM_LEGACY[application.status]
        candidacy.save(update_fields=['stage', 'updated_at'])
        StageHistory.objects.create(candidacy=candidacy, from_stage=previous, to_stage=candidacy.stage,
                                    note='Statut modifié depuis la fiche de candidature')
    return candidacy


@transaction.atomic
def advance(candidacy, stage, user, note='', feedback=''):
    """Move a candidate. ``feedback`` is the only text ever sent to the candidate."""
    candidacy = Candidacy.objects.select_for_update().select_related('application').get(pk=candidacy.pk)
    previous = Stage(candidacy.stage)
    if stage == previous:
        return candidacy
    if stage not in TRANSITIONS[previous]:
        raise ValidationError(f'Passage impossible de « {previous.label} » à « {Stage(stage).label} ».')
    candidacy.stage = stage
    if stage == S.REJECTED:
        candidacy.rejection_reason = note
    candidacy.save(update_fields=['stage', 'rejection_reason', 'updated_at'])
    StageHistory.objects.create(candidacy=candidacy, from_stage=previous, to_stage=stage, note=note[:255],
                                changed_by=user)
    application = candidacy.application
    if application.status != TO_LEGACY[stage]:
        application.status = TO_LEGACY[stage]
        application._decision_feedback = feedback
        application.save(update_fields=['status', 'updated_at'])
    return candidacy


def move_on_board(candidacy, stage, user):
    if stage in (S.OFFER_SENT, S.ACCEPTED, S.INTERVIEW_SCHEDULED):
        raise ValidationError('Cette étape découle d’un entretien ou d’une offre : créez-les depuis la fiche.')
    advance(candidacy, stage, user)


def reject(candidacy, user, reason, feedback=''):
    advance(candidacy, S.REJECTED, user, note=reason, feedback=feedback)


@transaction.atomic
def interview_saved(interview, user, creating):
    if creating:
        candidacy = interview.candidacy
        if candidacy.stage in (S.SUBMITTED, S.REVIEW):
            advance(candidacy, S.SHORTLISTED, user)
        advance(candidacy, S.INTERVIEW_SCHEDULED, user, note=f'{timezone.localtime(interview.scheduled_at):%d/%m/%Y %H:%M}')


def invite_interviewers(interview, users):
    notify(users, 'Entretien à mener', f'{interview.candidacy} — {timezone.localtime(interview.scheduled_at):%d/%m/%Y à %H:%M}',
           category=Category.RECRUITMENT, link=f'/erp/recruitment/interviews/{interview.pk}/')


@transaction.atomic
def complete_interview(interview, user):
    interview.status = 'completed'
    interview.save(update_fields=['status', 'updated_at'])
    if interview.candidacy.stage == S.INTERVIEW_SCHEDULED:
        advance(interview.candidacy, S.INTERVIEWED, user)


@transaction.atomic
def cancel_interview(interview, user):
    interview.status = 'cancelled'
    interview.save(update_fields=['status', 'updated_at'])
    remaining = Interview.objects.filter(candidacy=interview.candidacy, status='scheduled').exists()
    if interview.candidacy.stage == S.INTERVIEW_SCHEDULED and not remaining:
        advance(interview.candidacy, S.SHORTLISTED, user, note='Entretien annulé')


# ------------------------------------------------------------------ offers

def submit_offer(offer, user):
    offer.status = 'pending'
    offer.save(update_fields=['status', 'updated_at'])
    notify(users_allowed('recruitment.approve_offer', exclude=user), "Offre d'embauche à approuver", str(offer),
           category=Category.APPROVAL, link=f'/erp/recruitment/offers/{offer.pk}/')


def approve_offer(offer, user):
    if offer.created_by_id == user.pk and not user.is_superuser:
        raise PermissionDenied('Une offre doit être approuvée par une autre personne que son auteur.')
    offer.status, offer.approved_by = 'approved', user
    offer.save(update_fields=['status', 'approved_by', 'updated_at'])


@transaction.atomic
def send_offer(offer, user):
    from django.conf import settings

    from apps.core.notifications.email import send_email_async

    if offer.expires_on < timezone.localdate():
        raise ValidationError("La date de validité de l'offre est dépassée.")
    if offer.candidacy.offers.filter(status='sent').exclude(pk=offer.pk).exists():
        raise ValidationError('Une autre offre est déjà en attente de réponse.')
    if offer.candidacy.stage != S.SELECTED:
        raise ValidationError('Le candidat doit être à l’étape « Retenue ».')
    offer.status = 'sent'
    offer.save(update_fields=['status', 'updated_at'])
    advance(offer.candidacy, S.OFFER_SENT, user)
    url = settings.SITE_URL + reverse('recruitment:offer', args=[offer.token])
    application = offer.candidacy.application
    transaction.on_commit(lambda: send_email_async(
        f'CGA — Offre d’embauche : {offer.position}', [application.email],
        template_name='job_offer.html',
        context={'name': application.full_name, 'position': str(offer.position), 'url': url,
                 'expires_on': offer.expires_on.strftime('%d/%m/%Y')}))
    return "Offre envoyée au candidat."


@transaction.atomic
def respond(offer, accepted, note=''):
    """Public answer through the secret link. One answer only."""
    offer = JobOffer.objects.select_for_update().get(pk=offer.pk)
    if not offer.is_answerable:
        raise ValidationError("Cette offre n'est plus ouverte à une réponse.")
    offer.status = 'accepted' if accepted else 'rejected'
    offer.responded_at, offer.response_note = timezone.now(), note[:500]
    offer.save(update_fields=['status', 'responded_at', 'response_note', 'updated_at'])
    advance(offer.candidacy, S.ACCEPTED if accepted else S.WITHDRAWN, None, note='Réponse du candidat')
    audit.record('offer.accepted' if accepted else 'offer.declined', offer, module='recruitment')
    notify(users_allowed('recruitment.update_offer'), 'Offre acceptée' if accepted else 'Offre déclinée', str(offer),
           category=Category.RECRUITMENT, link=f'/erp/recruitment/offers/{offer.pk}/')
    return offer


@transaction.atomic
def hire(offer, user):
    """Create the employee file and a draft contract from an accepted offer."""
    from apps.hr.models import Employee, EmploymentContract
    from apps.hr.services import track_employee

    candidacy = Candidacy.objects.select_for_update().get(pk=offer.candidacy_id)
    if candidacy.employee_id:
        raise ValidationError('Cet employé a déjà été créé.')
    application = candidacy.application
    first, _, last = application.full_name.partition(' ')
    employee = Employee.objects.create(
        first_name=application.first_name or first, last_name=application.last_name or last or first,
        personal_email=application.email, personal_phone=application.phone, department=offer.position.department,
        position=offer.position, hired_on=offer.start_date, created_by=user)
    track_employee(employee, None, user)
    EmploymentContract.objects.create(
        employee=employee, contract_type=offer.contract_type, position=offer.position, start_date=offer.start_date,
        end_date=offer.end_date, salary=offer.salary, currency=offer.currency, terms=offer.terms, created_by=user)
    candidacy.employee = employee
    candidacy.save(update_fields=['employee', 'updated_at'])
    return f'Employé {employee.employee_number} créé avec un contrat en brouillon.'
