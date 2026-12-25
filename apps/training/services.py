from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from .models import CertificateTemplate, Enrollment, Participant, TrainingCertificate, TrainingCohort

PASS_MARK = 50
MIN_ATTENDANCE = 70


@transaction.atomic
def confirm(enrollment, user):
    cohort = TrainingCohort.objects.select_for_update().get(pk=enrollment.cohort_id)
    if cohort.seats_left <= 0:
        raise ValidationError('Cette session est complète.')
    enrollment.status = 'confirmed'
    enrollment.save()
    return 'Inscription confirmée.'


def withdraw(enrollment, user):
    enrollment.status = 'withdrawn'
    enrollment.save()
    return 'Abandon enregistré.'


def decide(enrollment, user):
    """Pass mark and attendance are applied the same way to everyone."""
    if enrollment.missing_results:
        raise ValidationError(f'{enrollment.missing_results} évaluation(s) sans note.')
    if enrollment.average is None:
        raise ValidationError('Saisissez au moins une note.')
    if enrollment.attendance_percent is None:
        raise ValidationError("Renseignez l'assiduité.")
    passed = enrollment.average >= PASS_MARK and enrollment.attendance_percent >= MIN_ATTENDANCE
    enrollment.status = 'completed' if passed else 'failed'
    enrollment.save()
    return f'{"Réussite" if passed else "Non validé"} : moyenne {enrollment.average}/100, assiduité {enrollment.attendance_percent} %.'


@transaction.atomic
def issue(enrollment, user, template=None):
    if enrollment.status != 'completed':
        raise ValidationError('Seule une formation réussie donne droit à un certificat.')
    if hasattr(enrollment, 'certificate'):
        raise ValidationError('Le certificat existe déjà.')
    template = template or CertificateTemplate.objects.order_by('-is_default').first()
    if template is None:
        raise ValidationError('Créez d’abord un modèle de certificat.')
    cohort = enrollment.cohort
    certificate = TrainingCertificate.objects.create(
        enrollment=enrollment, template=template, recipient_name=enrollment.participant.full_name, title=cohort.program.title, created_by=user,
        body=template.body.format(programme=cohort.program.title, heures=cohort.program.hours, session=cohort.name,
                                  debut=f'{cohort.start_date:%d/%m/%Y}', fin=f'{cohort.end_date:%d/%m/%Y}'))
    return f'Certificat {certificate.number} délivré.'


def issue_all(cohort, user):
    ready = Enrollment.objects.filter(cohort=cohort, status='completed', certificate=None)
    count = ready.count()
    for enrollment in ready:
        issue(enrollment, user)
    return f'{count} certificat(s) délivré(s).'


def revoke(certificate, user, reason):
    certificate.status, certificate.revoked_at, certificate.revoked_reason = 'revoked', timezone.now(), reason
    certificate.save()
    return 'Certificat révoqué : la vérification publique l’indique.'


def reinstate(certificate, user):
    certificate.status, certificate.revoked_at, certificate.revoked_reason = 'issued', None, ''
    certificate.save()
    return 'Certificat rétabli.'


def apply(cohort, *, full_name, email, phone, organization, motivation):
    """Public application. An existing participant's record is never overwritten by a stranger."""
    participant, _ = Participant.objects.get_or_create(email=email.strip().lower(), defaults={
        'full_name': full_name, 'phone': phone, 'organization': organization})
    return Enrollment.objects.get_or_create(cohort=cohort, participant=participant, defaults={'motivation': motivation})


def masked(name):
    """« Amina Kabila » becomes « Amina K. »: enough to compare with the paper."""
    first, *rest = name.split()
    return ' '.join([first, *(f'{part[0]}.' for part in rest)])


def lookup(number):
    """Any CGA certificate, training or internship, by its number."""
    from apps.internships.models import Certificate
    number = (number or '').strip().upper()
    found = TrainingCertificate.objects.filter(number=number).first()
    if found:
        return {'number': found.number, 'valid': found.status == 'issued', 'status': found.get_status_display(), 'title': found.title,
                'issued_on': found.issued_on, 'holder': masked(found.recipient_name), 'kind': 'Formation'}
    found = Certificate.objects.exclude(status='draft').select_related('intern__internship').filter(certificate_number__iexact=number).first()
    if found:
        return {'number': found.certificate_number, 'valid': found.status == 'issued', 'status': found.get_status_display(),
                'title': found.intern.internship.title, 'issued_on': found.issue_date, 'holder': masked(found.intern.full_name), 'kind': 'Stage'}
    return None
