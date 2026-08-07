from django.contrib.auth.mixins import LoginRequiredMixin
from django.core.exceptions import PermissionDenied

from .permissions import has_permission


class RoleRequiredMixin(LoginRequiredMixin):
    roles = []

    def dispatch(self, request, *args, **kwargs):
        if not request.user.is_authenticated:
            return self.handle_no_permission()
        if request.user.is_superuser or not self.roles:
            return super().dispatch(request, *args, **kwargs)
        user_roles = request.user.roles.values_list('code', flat=True)
        if not set(self.roles) & set(user_roles):
            raise PermissionDenied
        return super().dispatch(request, *args, **kwargs)


class PermissionRequiredMixin(LoginRequiredMixin):
    permission_code = None

    def dispatch(self, request, *args, **kwargs):
        if not request.user.is_authenticated:
            return self.handle_no_permission()
        if not self.permission_code or has_permission(request.user, self.permission_code):
            return super().dispatch(request, *args, **kwargs)
        raise PermissionDenied


class SearchMixin:
    search_fields = []
    search_query = 'q'

    def get_queryset(self):
        qs = super().get_queryset()
        term = self.request.GET.get(self.search_query, '').strip()
        if term and self.search_fields:
            from django.db.models import Q
            query = Q()
            for field in self.search_fields:
                query |= Q(**{f'{field}__icontains': term})
            qs = qs.filter(query)
        self.search_term = term
        return qs

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['search_term'] = getattr(self, 'search_term', '')
        return context


class StatusFilterMixin:
    status_param = 'status'

    def get_queryset(self):
        qs = super().get_queryset()
        status = self.request.GET.get(self.status_param, '').strip()
        if status:
            qs = qs.filter(status=status)
        self.status_value = status
        return qs

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['status_value'] = getattr(self, 'status_value', '')
        return context
