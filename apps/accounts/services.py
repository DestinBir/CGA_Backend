"""Password reset and the second step of the login."""
import logging

from django.conf import settings
from django.urls import reverse
from django.utils import timezone
from django.utils.html import escape

from .models import PasswordResetCode, User

logger = logging.getLogger(__name__)

PENDING = 'two_factor_login'
PENDING_SECONDS = 5 * 60


def send_reset(user, request):
    """Send a link valid 15 minutes. A new link cancels the previous ones."""
    from apps.core.notifications.email import send_email_async

    PasswordResetCode.objects.filter(user=user, is_used=False).update(is_used=True)
    reset = PasswordResetCode.objects.create(user=user)
    path = reverse('accounts:reset_password', args=[reset.code])
    # In production the link never depends on the Host header sent by the visitor.
    link = request.build_absolute_uri(path) if settings.DEBUG else settings.SITE_URL + path
    name = escape(user.get_full_name() or user.get_username())
    message = (
        f'<p>Bonjour {name},</p>'
        '<p>Une réinitialisation de votre mot de passe a été demandée. Ce lien est valable 15 minutes :</p>'
        f'<p><a href="{link}">Choisir un nouveau mot de passe</a></p><p>{link}</p>'
        "<p>Si vous n'êtes pas à l'origine de cette demande, ignorez ce message : votre mot de passe reste inchangé.</p>"
        "<p>L'équipe CGA</p>")
    try:
        send_email_async('CGA - Réinitialisation de votre mot de passe', [user.email], html_message=message)
    except Exception:
        logger.exception('Password reset e-mail could not be sent')


def request_reset(email, request):
    """Say nothing about which addresses have an account."""
    for user in User.objects.filter(email__iexact=email, is_active=True)[:5]:
        send_reset(user, request)


def start_two_factor(request, user, remember, next_url):
    request.session[PENDING] = {
        'user': user.pk, 'backend': user.backend, 'at': timezone.now().timestamp(), 'remember': remember, 'next': next_url}


def pending_login(request):
    """(user, details) of a login waiting for its code, or (None, None)."""
    data = request.session.get(PENDING)
    if not data or timezone.now().timestamp() - data['at'] > PENDING_SECONDS:
        request.session.pop(PENDING, None)
        return None, None
    user = User.objects.filter(pk=data['user'], is_active=True).first()
    return (user, data) if user else (None, None)
