import logging

from django.contrib.auth import get_user_model
from django.utils.crypto import get_random_string

logger = logging.getLogger(__name__)

INTERN_ROLE = 'internship'


def _generate_username(user, first_name='', last_name='', email=''):
    """Génère un username unique basé sur le nom ou l'email."""
    User = get_user_model()
    base = (first_name or '').strip().lower() or email.split('@')[0]
    base = ''.join(c for c in base if c.isalnum() or c in '._-') or 'candidat'
    username = base
    counter = 1
    while User.objects.filter(username__iexact=username).exclude(pk=user.pk if user else None).exists():
        username = f'{base}{counter}'
        counter += 1
    return username


def ensure_applicant_user(application):
    """
    Récupère ou crée le compte utilisateur correspondant au candidat.
    Le compte est créé sans mot de passe utilisable: il ne pourra se
    connecter qu'après acceptation (identifiants envoyés par email).
    """
    User = get_user_model()

    user = None
    if application.applicant_id:
        user = application.applicant
    elif application.email:
        user = User.objects.filter(email__iexact=application.email.strip()).first()

    created = False
    if not user:
        user = User(
            username=_generate_username(
                None,
                first_name=application.first_name,
                last_name=application.last_name,
                email=application.email,
            ),
            email=(application.email or '').strip().lower(),
            first_name=(application.first_name or '').strip(),
            last_name=(application.last_name or '').strip(),
            phone=getattr(application, 'phone', '') or '',
            role='employee',
            is_active=True,
        )
        user.set_unusable_password()
        user.save()
        created = True
        logger.info('Compte candidat créé: %s (%s)', user.username, user.email)

    # Enrichissement du profil avec les infos de la candidature
    changed = []
    if not user.first_name and application.first_name:
        user.first_name = application.first_name.strip()
        changed.append('first_name')
    if not user.last_name and application.last_name:
        user.last_name = application.last_name.strip()
        changed.append('last_name')
    if not user.phone and getattr(application, 'phone', ''):
        user.phone = application.phone
        changed.append('phone')
    if changed:
        user.save(update_fields=changed)

    if application.applicant_id != user.pk:
        application.applicant = user
        application.save(update_fields=['applicant'])

    return user, created


def subscribe_applicant_to_job_newsletter(application):
    """Abonne le candidat à la newsletter des annonces d'emploi."""
    from website.models import NewsletterSubscription

    return NewsletterSubscription.subscribe(
        email=application.email,
        name=application.full_name,
        phone=getattr(application, 'phone', ''),
        source='job_application',
        auto_confirm=True,
    )


def handle_application_acceptance(application):
    """
    Appelé quand une candidature passe au statut 'accepted'.
    - Le compte utilisateur passe au rôle stagiaire (internship).
    - Un mot de passe par défaut est généré et envoyé par email.
    - Pour les stages, la fiche Stagiaire (Intern) est créée/liée.
    """
    user, created = ensure_applicant_user(application)

    default_password = get_random_string(10)
    user.set_password(default_password)
    user.role = INTERN_ROLE
    user.is_active = True
    user.must_change_password = True
    user.save(update_fields=['password', 'role', 'is_active', 'must_change_password'])
    logger.info('Candidature %s acceptée: %s devient %s.', application.pk, user.username, INTERN_ROLE)

    intern = None
    if application.job_id and application.job.category == 'internship':
        intern = _ensure_intern_record(application, user)

    return {
        'user': user,
        'username': user.username,
        'password': default_password,
        'created_account': created,
        'intern': intern,
    }


def _ensure_intern_record(application, user):
    """Crée (si besoin) la fiche stagiaire liée à la candidature acceptée."""
    from datetime import timedelta

    from django.utils import timezone

    from internships.models import Intern

    intern = Intern.objects.filter(application=application).first()
    if intern is None:
        start_date = timezone.localdate()
        intern = Intern.objects.create(
            application=application,
            user=user,
            job=application.job,
            full_name=application.full_name,
            university=application.university or '',
            country=application.country or '',
            photo=application.photo or None,
            skills=application.skills or '',
            github=application.github_url or '',
            linkedin=application.linkedin_url or '',
            portfolio=application.portfolio_url or '',
            bio=application.cover_letter or '',
            start_date=start_date,
            end_date=start_date + timedelta(days=90),
            status='active',
            is_public=True,
            created_by=user,
        )
    else:
        changed = False
        if intern.user_id != user.pk:
            intern.user = user
            changed = True
        if application.job_id and intern.job_id != application.job_id:
            intern.job = application.job
            changed = True
        if changed:
            intern.save()

    return intern


def process_new_application(application):
    """
    Actions exécutées à chaque nouvelle candidature:
    création du compte utilisateur, abonnement newsletter annonces d'emploi.
    (Les emails de réception sont gérés dans core.notifications.email.)
    """
    user, created = ensure_applicant_user(application)
    subscription = subscribe_applicant_to_job_newsletter(application)
    return {'user': user, 'created_account': created, 'subscription': subscription}
