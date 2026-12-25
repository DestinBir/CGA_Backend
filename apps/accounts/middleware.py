from django.conf import settings
from django.shortcuts import redirect
from django.urls import reverse

from apps.access.totp import is_enabled


class MustChangePasswordMiddleware:
    """
    Redirect authenticated users who must change their password
    to the password change page. Exempts the password change view
    itself, logout, and admin to avoid redirect loops.
    """

    EXEMPT_URL_NAMES = {
        'accounts:password_change',
        'accounts:logout',
        'accounts:forgot_password',
        'accounts:reset_password',
        'admin:index',
        'admin:logout',
    }

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if request.user.is_authenticated and getattr(request.user, 'must_change_password', False):
            password_change_path = reverse('accounts:password_change')
            url_name = request.resolver_match.url_name if request.resolver_match else ''
            namespace = request.resolver_match.namespace if request.resolver_match else ''
            full_name = f'{namespace}:{url_name}' if namespace else url_name

            is_password_change_request = (
                request.path == password_change_path
                or request.path.rstrip('/') == password_change_path.rstrip('/')
            )
            if (
                not is_password_change_request
                and full_name not in self.EXEMPT_URL_NAMES
                and not request.path.startswith('/admin/')
            ):
                return redirect(password_change_path)

        if self._needs_two_factor(request):
            return redirect('access:me')

        return self.get_response(request)

    @staticmethod
    def _needs_two_factor(request):
        user = request.user
        if not user.is_authenticated or user.role not in settings.TWO_FACTOR_REQUIRED_ROLES:
            return False
        allowed = (reverse('access:me'), '/accounts/', '/static/', '/media/')
        return not request.path.startswith(allowed) and not is_enabled(user)
