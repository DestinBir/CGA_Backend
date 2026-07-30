import logging
from datetime import timedelta

from django.utils import timezone
from django.core.cache import cache

logger = logging.getLogger(__name__)


class AutoMarkOverdueMiddleware:
    """
    Automatically marks SENT invoices as OVERDUE when past their due date.
    Runs at most once every 24 hours, triggered by any dashboard request.
    """

    CACHE_KEY = 'auto_overdue_last_run'
    RUN_INTERVAL = timedelta(hours=24)

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        path = request.path
        if path.startswith('/dashboard/') and request.method == 'GET':
            self._check_overdue_invoices()
        return self.get_response(request)

    def _check_overdue_invoices(self):
        last_run = cache.get(self.CACHE_KEY)
        now = timezone.now()

        if last_run and (now - last_run) < self.RUN_INTERVAL:
            return

        cache.set(self.CACHE_KEY, now, timeout=None)

        try:
            from core.status import InvoiceStatus
            from finance.models import Invoice

            today = now.date()
            overdue = Invoice.objects.filter(
                status=InvoiceStatus.SENT,
                due_date__lt=today,
            )
            count = overdue.count()
            if count:
                overdue.update(status=InvoiceStatus.OVERDUE)
                logger.info('Auto-marked %d invoice(s) as OVERDUE', count)
        except Exception:
            logger.exception('Auto-mark overdue invoices failed')


class TrackingMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if not request.session.session_key:
            request.session.create()

        response = self.get_response(request)

        path = request.path
        if path.startswith('/static/') or path.startswith('/admin/'):
            return response

        from .models import Visite

        x_forwarded_for = request.META.get('HTTP_X_FORWARDED_FOR')
        ip = x_forwarded_for.split(',')[0] if x_forwarded_for else request.META.get('REMOTE_ADDR')

        Visite.objects.create(
            session_key=request.session.session_key,
            page_url=path,
            ip_address=ip,
        )

        return response
