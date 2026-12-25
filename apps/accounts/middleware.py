from django.conf import settings
from django.shortcuts import redirect
from django.urls import reverse

from apps.access.services import active_roles
from apps.access.totp import is_enabled


class MustChangePasswordMiddleware:
    """
    Redirect authenticated users who must change their password
    to the password change page. Exempts the password change view
    itself and logout to avoid redirect loops.
    """

    EXEMPT_URL_NAMES = ('accounts:password_change', 'accounts:logout', 'accounts:forgot_password')

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if request.user.is_authenticated and getattr(request.user, 'must_change_password', False):
            # The route is not resolved yet at this point: compare addresses, not names.
            exempt = {reverse(name) for name in self.EXEMPT_URL_NAMES}
            if request.path not in exempt and not request.path.startswith(('/static/', '/accounts/password/reset/')):
                return redirect('accounts:password_change')

        if self._needs_two_factor(request):
            return redirect('access:me')

        return self.get_response(request)

    @staticmethod
    def _needs_two_factor(request):
        user = request.user
        required = set(settings.TWO_FACTOR_REQUIRED_ROLES)
        if not required or not user.is_authenticated:
            return False
        if request.path.startswith((reverse('access:me'), '/accounts/', '/static/')):
            return False
        # Roles added next to the main one count too.
        held = user.role in required or active_roles(user).filter(slug__in=required).exists()
        return held and not is_enabled(user)
