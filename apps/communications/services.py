from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from apps.website.models import Newsletter, NewsletterLog, NewsletterSubscription

from .models import CampaignTarget, Suppression


def recipients(newsletter):
    """The only definition of who receives a campaign."""
    active = NewsletterSubscription.objects.filter(status='active').exclude(email__in=Suppression.objects.values('email'))
    target = CampaignTarget.objects.filter(newsletter=newsletter).first() if newsletter.pk else None
    if target is None:
        return active
    chosen = set()
    for audience in target.audiences.all():
        chosen |= set(audience.subscribers().values_list('pk', flat=True))
    return active.filter(pk__in=chosen)


def set_target(newsletter, user, audiences):
    if audiences:
        target, _ = CampaignTarget.objects.get_or_create(newsletter=newsletter, defaults={'created_by': user})
        target.audiences.set(audiences)
    else:
        CampaignTarget.objects.filter(newsletter=newsletter).delete()
    newsletter.update_recipient_count()
    return f'{newsletter.recipient_count} destinataire(s).'


def use_template(newsletter, user, template):
    newsletter.subject, newsletter.content_html = template.subject, template.content_html
    newsletter.save()
    return 'Modèle appliqué.'


def schedule(newsletter, user, scheduled_at):
    if scheduled_at <= timezone.now():
        raise ValidationError('Choisissez une date future.')
    if not recipients(newsletter).exists():
        raise ValidationError('Aucun destinataire pour cette campagne.')
    newsletter.scheduled_at, newsletter.status = scheduled_at, 'scheduled'
    newsletter.save()
    return f'Envoi programmé le {timezone.localtime(scheduled_at):%d/%m/%Y à %H:%M}.'


def unschedule(newsletter, user):
    newsletter.scheduled_at, newsletter.status = None, 'draft'
    newsletter.save()
    return 'Programmation annulée.'


def send_test(newsletter, user):
    from apps.core.notifications.email import send_email_with_template
    if not user.email:
        raise ValidationError('Votre compte n’a pas d’adresse e-mail.')
    sent = send_email_with_template(subject=f'[Test] {newsletter.subject}', recipient_list=[user.email], template_name='newsletter_send.html', context={
        'subscriber_name': user.get_full_name() or user.username, 'subscriber_email': user.email, 'content_html': newsletter.content_html,
        'newsletter_title': newsletter.title, 'unsubscribe_url': '#'})
    if not sent:
        raise ValidationError('Le serveur d’e-mail n’a pas accepté le message.')
    return f'Test envoyé à {user.email}.'


def send_now(newsletter, user, confirmation):
    """Real mailing: the sender retypes the number of recipients."""
    count = recipients(newsletter).count()
    if not count:
        raise ValidationError('Aucun destinataire pour cette campagne.')
    if confirmation != count:
        raise ValidationError(f'Cette campagne compte {count} destinataire(s) : saisissez ce nombre pour confirmer.')
    from apps.core.tasks import send_newsletter_task
    transaction.on_commit(lambda: send_newsletter_task.delay(newsletter.pk))
    return f'Envoi lancé vers {count} destinataire(s).'


@transaction.atomic
def record_bounce(email, reason='bounce', detail='', user=None):
    email = email.strip().lower()
    suppression, created = Suppression.objects.get_or_create(email=email, defaults={'reason': reason, 'detail': detail[:255], 'created_by': user})
    last = NewsletterLog.objects.filter(email__iexact=email, status='success').order_by('-sent_at').first()
    if created and last and reason == 'bounce':
        last.status, last.error_message = 'bounced', detail
        last.save()
        newsletter = Newsletter.objects.select_for_update().get(pk=last.newsletter_id)
        newsletter.bounced_count += 1
        newsletter.sent_count = max(newsletter.sent_count - 1, 0)
        newsletter.save()
    return suppression
