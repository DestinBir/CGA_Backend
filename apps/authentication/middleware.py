from django.shortcuts import redirect
from django.urls import reverse


class MustChangePasswordMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        user = getattr(request, 'user', None)
        if (
            user.is_authenticated
            and user.must_change_password
            and request.path not in (
                reverse('authentication:change_password'),
                reverse('authentication:logout'),
            )
            and not request.path.startswith('/admin/')
            and not request.path.startswith('/static/')
            and not request.path.startswith('/media/')
        ):
            return redirect('authentication:change_password')
        return response
