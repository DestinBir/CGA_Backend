import logging
from datetime import timedelta

from django.utils import timezone
from django.core.cache import cache

logger = logging.getLogger(__name__)


class AutoMarkOverdueMiddleware:
    """
    Automatically marks SENT invoices as OVERDUE when past their due date.
    Dispatches the work to a Celery task (also scheduled on a timer by beat).
    Runs at most once every 24 hours per process, triggered by dashboard requests.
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
            from apps.core.tasks import check_overdue_invoices_task

            check_overdue_invoices_task.delay()
        except Exception as exc:
            logger.warning('Celery broker unavailable (%s); running overdue check inline', exc)
            check_overdue_invoices_task.run()


class TrackingMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        try:
            if response.status_code == 200:      # a mistyped address or a redirect is not a visit
                self._track(request)
        except Exception as exc:  # tracking must never break a page load
            logger.warning('Visit tracking failed for %s: %s', request.path, exc)
        return response

    def _track(self, request):
        from .tracking import client_ip, is_trackable, resolve_country, should_dedupe

        if request.method != 'GET':
            return
        if request.headers.get('x-requested-with') == 'XMLHttpRequest':
            return
        if not is_trackable(request.path):
            return
        if request.COOKIES.get('cga_consent') == 'no':
            return

        if not request.session.session_key:
            request.session.create()

        session_key = request.session.session_key
        if not session_key:
            return
        if should_dedupe(session_key, request.path):
            return

        from .models import Visite

        ip = client_ip(request)
        country, country_code = resolve_country(ip)

        Visite.objects.create(
            session_key=session_key,
            page_url=request.path,
            ip_address=ip,
            country=country,
            country_code=country_code,
        )
