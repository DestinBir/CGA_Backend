from django.core.exceptions import PermissionDenied
from django.shortcuts import redirect


def has_permission(user, code):
    if not user or not user.is_authenticated:
        return False
    if user.is_superuser:
        return True
    return user.roles.filter(permissions__code=code).exists()


def permission_required(code):
    def decorator(view_func):
        def wrapper(request, *args, **kwargs):
            if has_permission(request.user, code):
                return view_func(request, *args, **kwargs)
            if not request.user.is_authenticated:
                return redirect('authentication:login')
            raise PermissionDenied
        return wrapper
    return decorator
