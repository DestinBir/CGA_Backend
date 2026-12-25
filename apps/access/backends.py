from .services import can


class ErpPermissionBackend:
    """Lets ``user.has_perm('hr.view_employee')`` and ``{{ perms.hr }}`` use the RBAC."""

    def authenticate(self, request, **credentials):
        return None

    def get_user(self, user_id):
        return None

    def has_perm(self, user_obj, perm, obj=None):
        return can(user_obj, perm, obj)

    def has_module_perms(self, user_obj, app_label):
        from .services import effective
        return user_obj.is_active and any(
            code.startswith(f'{app_label}.') for code in effective(user_obj).granted)
