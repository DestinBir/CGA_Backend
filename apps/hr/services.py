from datetime import date, timedelta

from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.utils import timezone

from apps.access import audit
from apps.access.services import end_sessions
from apps.notifications.models import Category
from apps.notifications.services import notify, users_allowed
from apps.organization.services import record_change

from .models import (
    Attendance, EmploymentContract, EmploymentHistory, LeaveRequest, LifecycleTask, SalaryRecord,
)

ONBOARDING = ['Créer le compte et les accès', 'Remettre le matériel', 'Présenter l’équipe et les outils',
              'Faire signer les politiques internes', 'Planifier le point à 30 jours']
OFFBOARDING = ['Organiser la passation', 'Récupérer le matériel', 'Retirer les accès',
               'Solder les congés et la paie', 'Remettre les documents de fin de contrat']
TRACKED = ('department', 'position', 'manager', 'branch')


def own_or_managed(user, queryset, prefix='employee'):
    """Employees see themselves and their direct reports; HR sees everyone."""
    from django.db.models import Q

    if user.allows('hr.manage_employee'):
        return queryset
    lead = f'{prefix}__' if prefix else ''
    return queryset.filter(Q(**{f'{lead}user': user}) | Q(**{f'{lead}manager__user': user}))


def track_employee(employee, previous, user):
    if previous is None:
        EmploymentHistory.objects.create(employee=employee, event='Embauche', recorded_by=user,
                                         changes={'hired_on': str(employee.hired_on)})
        return
    changes = {f: [str(getattr(previous, f) or ''), str(getattr(employee, f) or '')]
               for f in TRACKED if getattr(previous, f'{f}_id') != getattr(employee, f'{f}_id')}
    if changes:
        EmploymentHistory.objects.create(employee=employee, event='Changement d’affectation', changes=changes,
                                         recorded_by=user)
        record_change('employee', f'Affectation de {employee}', user,
                      {k: v[0] for k, v in changes.items()}, {k: v[1] for k, v in changes.items()})


def _checklist(employee, kind, titles, user, start):
    if employee.lifecycle_tasks.filter(kind=kind, status='todo').exists():
        raise ValidationError('Un parcours de ce type est déjà en cours.')
    LifecycleTask.objects.bulk_create([
        LifecycleTask(employee=employee, kind=kind, title=title, assignee=user, created_by=user,
                      due_date=start + timedelta(days=2 * i)) for i, title in enumerate(titles)])


def start_onboarding(employee, user):
    _checklist(employee, 'onboarding', ONBOARDING, user, max(employee.hired_on, timezone.localdate()))
    return "Parcours d'intégration créé."


def start_offboarding(employee, user):
    _checklist(employee, 'offboarding', OFFBOARDING, user, timezone.localdate())
    return 'Parcours de départ créé.'


@transaction.atomic
def terminate(employee, user, left_on: date, reason: str):
    if left_on < employee.hired_on:
        raise ValidationError("La sortie ne peut pas précéder l'embauche.")
    if employee.user_id and employee.user_id == user.pk:
        raise PermissionDenied('Vous ne pouvez pas traiter votre propre sortie.')
    employee.status, employee.left_on = 'terminated', left_on
    employee.save(update_fields=['status', 'left_on', 'updated_at'])
    employee.contracts.filter(status='active').update(status='terminated', end_date=left_on)
    employee.leave_requests.filter(status='pending').update(status='cancelled')
    EmploymentHistory.objects.create(employee=employee, event='Sortie', recorded_by=user,
                                     changes={'left_on': str(left_on), 'reason': reason})
    account = employee.user
    if account and account.is_active and not account.is_superuser:
        account.is_active = False
        account.save(update_fields=['is_active'])
        end_sessions(account)
        audit.record('account.suspend', account, user=user, module='hr', changes={'reason': "Sortie de l'employé"})
    return 'Sortie enregistrée ; les accès du compte ont été suspendus.'


@transaction.atomic
def activate_contract(contract, user):
    active = contract.employee.contracts.select_for_update().filter(status='active').exclude(pk=contract.pk)
    for previous in active:
        if previous.start_date >= contract.start_date:
            raise ValidationError('Un contrat plus récent est déjà en vigueur.')
        previous.status = 'ended'
        previous.end_date = min(filter(None, [previous.end_date, contract.start_date - timedelta(days=1)]))
        previous.save(update_fields=['status', 'end_date', 'updated_at'])
    contract.status = 'active'
    contract.save(update_fields=['status', 'updated_at'])
    SalaryRecord.objects.get_or_create(
        employee=contract.employee, effective_from=contract.start_date,
        defaults={'amount': contract.salary, 'currency': contract.currency, 'created_by': user,
                  'reason': f'Contrat {contract.get_contract_type_display()}'})
    EmploymentHistory.objects.create(employee=contract.employee, event='Contrat activé', recorded_by=user,
                                     changes={'type': contract.contract_type, 'start': str(contract.start_date)})


@transaction.atomic
def terminate_contract(contract, user, end_date, reason):
    if end_date < contract.start_date:
        raise ValidationError('La fin ne peut pas précéder le début.')
    contract.status, contract.end_date = 'terminated', end_date
    contract.save(update_fields=['status', 'end_date', 'updated_at'])
    EmploymentHistory.objects.create(employee=contract.employee, event='Contrat résilié', recorded_by=user,
                                     changes={'end': str(end_date), 'reason': reason})


# ------------------------------------------------------------------ leave

def leave_balance(employee, leave_type, year):
    """Remaining working days, or None when the type is unlimited."""
    if not leave_type.annual_days:
        return None
    used = sum(r.days for r in LeaveRequest.objects.filter(
        employee=employee, leave_type=leave_type, status='approved', start_date__year=year))
    return leave_type.annual_days - used


def request_created(leave, user):
    reviewers = [leave.employee.manager.user] if leave.employee.manager and leave.employee.manager.user_id else \
        users_allowed('hr.approve_leave_request', exclude=user)
    notify(reviewers, 'Demande de congé à traiter', f'{leave.employee} : {leave.days} jour(s) dès le '
           f'{leave.start_date:%d/%m/%Y}.', category=Category.APPROVAL, link=f'/erp/hr/leave-requests/{leave.pk}/')


def _review(leave, user, status, note):
    if leave.employee.user_id == user.pk:
        raise PermissionDenied('Vous ne pouvez pas traiter votre propre demande.')
    leave.status, leave.reviewed_by, leave.reviewed_at, leave.review_note = status, user, timezone.now(), note
    leave.save(update_fields=['status', 'reviewed_by', 'reviewed_at', 'review_note', 'updated_at'])
    notify([leave.employee.user], f'Congé {leave.get_status_display().lower()}',
           f'Votre demande du {leave.start_date:%d/%m/%Y} au {leave.end_date:%d/%m/%Y} est traitée. {note}'.strip(),
           category=Category.HR, link=f'/erp/hr/leave-requests/{leave.pk}/')


@transaction.atomic
def approve_leave(leave, user, note=''):
    # Lock the employee so two approvals cannot both pass the balance check.
    type(leave.employee).objects.select_for_update().get(pk=leave.employee_id)
    balance = leave_balance(leave.employee, leave.leave_type, leave.start_date.year)
    if balance is not None and leave.days > balance:
        raise ValidationError(f'Solde insuffisant : {balance} jour(s) restant(s) pour {leave.days} demandé(s).')
    _review(leave, user, 'approved', note)
    for offset in range((leave.end_date - leave.start_date).days + 1):
        day = leave.start_date + timedelta(days=offset)
        if day.weekday() < 5:
            Attendance.objects.update_or_create(employee=leave.employee, date=day, defaults={'status': 'leave'})


def reject_leave(leave, user, note):
    _review(leave, user, 'rejected', note)


@transaction.atomic
def cancel_leave(leave, user):
    if leave.status == 'approved':
        if leave.start_date <= timezone.localdate():
            raise ValidationError('Un congé commencé ne peut plus être annulé.')
        leave.employee.attendances.filter(status='leave', date__range=(leave.start_date, leave.end_date)).delete()
    leave.status = 'cancelled'
    leave.save(update_fields=['status', 'updated_at'])


# ------------------------------------------------------------------ reviews & tasks

def submit_review(review, user):
    review.status, review.reviewer = 'submitted', review.reviewer or user
    review.save(update_fields=['status', 'reviewer', 'updated_at'])
    notify([review.employee.user], 'Votre évaluation est disponible', 'Consultez-la et ajoutez votre commentaire.',
           category=Category.HR, link=f'/erp/hr/reviews/{review.pk}/')


def acknowledge_review(review, user, comment=''):
    if review.employee.user_id != user.pk:
        raise PermissionDenied("Seul l'employé évalué peut accuser réception.")
    review.status, review.employee_comment = 'completed', comment
    review.save(update_fields=['status', 'employee_comment', 'updated_at'])


def complete_task(task, user):
    task.status, task.completed_at = 'done', timezone.now()
    task.save(update_fields=['status', 'completed_at', 'updated_at'])


def expire_contracts(today=None):
    """Daily job: fixed-term contracts past their end date."""
    today = today or timezone.localdate()
    return EmploymentContract.objects.filter(status='active', end_date__lt=today).update(status='ended')
