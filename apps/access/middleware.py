from datetime import timedelta

from django.core.exceptions import PermissionDenied
from django.utils import timezone

from apps.core.utils.ip import client_ip

from . import audit
from .context import Actor, reset_actor, set_actor
from .models import AccessLog, UserSession

TOUCH_EVERY = timedelta(minutes=5)


class ActorMiddleware:
    """Expose the acting user to services and keep the session list fresh."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        user = request.user if request.user.is_authenticated else None
        token = set_actor(Actor(user=user, ip=client_ip(request),
                                user_agent=request.META.get('HTTP_USER_AGENT', '')))
        try:
            if user is not None and request.session.session_key:
                now = timezone.now()
                UserSession.objects.filter(
                    session_key=request.session.session_key, last_seen_at__lt=now - TOUCH_EVERY,
                ).update(last_seen_at=now)
            response = self.get_response(request)
            if response.status_code == 403 and user is not None:
                reason = getattr(request, '_denied_reason', '') or f'{request.method} {request.path}'
                audit.log_access(AccessLog.Event.DENIED, user, reason)
            return response
        finally:
            reset_actor(token)

    def process_exception(self, request, exception):
        if isinstance(exception, PermissionDenied):
            request._denied_reason = str(exception)
        return None
