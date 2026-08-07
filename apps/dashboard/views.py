from django.contrib.auth.mixins import LoginRequiredMixin
from django.db.models import Count, Sum
from django.utils import timezone
from django.views.generic import TemplateView

from apps.deliveries.models import Delivery
from apps.inventory.models import InventoryItem
from apps.invoices.models import Invoice
from apps.orders.models import Order
from apps.payments.models import Payment
from apps.proformas.models import Proforma
from apps.quotations.models import Quotation


class DashboardView(LoginRequiredMixin, TemplateView):
    template_name = 'dashboard/index.html'

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        today = timezone.localdate()

        invoices = Invoice.objects.filter(status__in=['sent', 'paid'])
        ctx['kpis'] = {
            'orders': Order.objects.count(),
            'revenue': sum(i.total for i in invoices),
            'pending_quotations': Quotation.objects.filter(status__in=['draft', 'sent']).count(),
            'pending_proformas': Proforma.objects.filter(status__in=['draft', 'sent']).count(),
            'unpaid_invoices': invoices.filter(status='sent').count(),
            'payments_today': Payment.objects.filter(date=today).count(),
            'deliveries_today': Delivery.objects.filter(date=today).count(),
            'critical_stock': sum(1 for i in InventoryItem.objects.all() if i.is_low),
        }

        ctx['recent_orders'] = Order.objects.select_related('customer')[:6]
        ctx['recent_quotations'] = Quotation.objects.select_related('customer')[:6]
        ctx['low_stock_items'] = [i for i in InventoryItem.objects.all()[:20] if i.is_low]

        months = self._last_months(6)
        ctx['months'] = months
        ctx['monthly_revenue'] = self._monthly_series(Invoice, months, 'issue_date', 'total')
        ctx['monthly_orders'] = self._monthly_series(Order, months, 'date', 'subtotal')
        ctx['popular_products'] = self._popular_products()
        return ctx

    def _last_months(self, n):
        months = []
        today = timezone.localdate()
        for i in range(n - 1, -1, -1):
            month = today.month - i
            year = today.year
            while month <= 0:
                month += 12
                year -= 1
            months.append({'year': year, 'month': month, 'label': f'{year}-{month:02d}'})
        return months

    def _monthly_series(self, model, months, date_field, sum_field):
        qs = model.objects.filter(**{f'{date_field}__year': months[0]['year']}).exclude(
            status='cancelled'
        )
        values = {}
        for month in months:
            if month['year'] < months[0]['year']:
                values[month['label']] = 0
                continue
            rows = qs.filter(**{f'{date_field}__month': month['month'], f'{date_field}__year': month['year']})
            total = sum(getattr(r, sum_field) for r in rows)
            values[month['label']] = float(total)
        return values

    def _popular_products(self):
        from apps.orders.models import OrderItem
        items = OrderItem.objects.values('description').annotate(
            qty=Sum('quantity'), count=Count('id')
        ).order_by('-qty')[:8]
        return [{'description': i['description'], 'qty': float(i['qty'] or 0), 'count': i['count']} for i in items]
