from django.shortcuts import redirect
from django.urls import resolve, Resolver404, reverse


class MustChangePasswordMiddleware:
    """
    Redirect authenticated users who must change their password
    to the password change page. Exempts the password change view
    itself, logout, and admin to avoid redirect loops.

    Note: request.resolver_match n'est pas encore défini dans le middleware,
    on résout donc l'URL manuellement via resolve().
    """

    EXEMPT_URL_NAMES = {
        'accounts:password_change',
        'accounts:logout',
    }

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if request.user.is_authenticated and request.user.must_change_password:
            if request.path.startswith('/admin/'):
                return self.get_response(request)

            try:
                match = resolve(request.path)
                namespace = match.namespace
                url_name = match.url_name or ''
                full_name = f'{namespace}:{url_name}' if namespace else url_name
            except Resolver404:
                full_name = ''

            if full_name not in self.EXEMPT_URL_NAMES:
                return redirect(reverse('accounts:password_change'))

        return self.get_response(request)
