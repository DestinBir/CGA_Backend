from datetime import timedelta

from django.contrib.auth.mixins import LoginRequiredMixin, UserPassesTestMixin
from django.utils.decorators import method_decorator
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.generic import ListView

from .models import LoginIPState, SecurityEvent


@method_decorator(never_cache, name='dispatch')
class SecurityMonitoringView(LoginRequiredMixin, UserPassesTestMixin, ListView):
    model = SecurityEvent
    template_name = 'dashboard/security/monitoring.html'
    context_object_name = 'events'
    paginate_by = 50

    def test_func(self):
        return self.request.user.allows('access.view_security')

    def get_queryset(self):
        queryset = super().get_queryset().select_related('user')
        kind = self.request.GET.get('kind', '')
        if kind in SecurityEvent.Kind.values:
            queryset = queryset.filter(kind=kind)
        return queryset

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        recent = SecurityEvent.objects.filter(timestamp__gte=timezone.now() - timedelta(hours=24))
        context.update({
            'page_title': 'Sécurité et accès',
            'kinds': SecurityEvent.Kind.choices,
            'selected_kind': self.request.GET.get('kind', ''),
            'failure_count': recent.filter(kind=SecurityEvent.Kind.LOGIN_FAILURE).count(),
            'blocked_count': recent.filter(kind=SecurityEvent.Kind.LOGIN_BLOCKED).count(),
            'denied_count': recent.filter(kind=SecurityEvent.Kind.ACCESS_DENIED).count(),
            'active_blocks': LoginIPState.objects.filter(blocked_until__gt=timezone.now()).order_by('-blocked_until')[:50],
        })
        return context
