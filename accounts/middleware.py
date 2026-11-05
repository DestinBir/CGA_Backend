from django.shortcuts import redirect
from django.urls import reverse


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
        if request.user.is_authenticated and request.user.must_change_password:
            url_name = request.resolver_match.url_name if request.resolver_match else ''
            namespace = request.resolver_match.namespace if request.resolver_match else ''
            full_name = f'{namespace}:{url_name}' if namespace else url_name

            if full_name not in self.EXEMPT_URL_NAMES and not request.path.startswith('/admin/'):
                return redirect(reverse('accounts:password_change'))

        return self.get_response(request)
