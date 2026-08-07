import csv

from django.contrib.auth.decorators import login_required
from django.http import HttpResponse
from django.shortcuts import render

from apps.core.pdf import render_pdf
from apps.settings.models import CompanySettings

REPORT_NAMES = {
    'customers': 'Clients',
    'orders': 'Commandes',
    'invoices': 'Factures',
    'payments': 'Paiements',
    'stock': 'Stocks',
    'production': 'Production',
    'deliveries': 'Livraisons',
}

REPORT_META = {
    'customers': {
        'title': 'Rapport des clients',
        'headers': ['Nom', 'Société', 'Téléphone', 'E-mail', 'Adresse', 'Créé le'],
        'rows': lambda qs: [[c.name, c.company, c.phone, c.email, c.address, c.created_at.strftime('%d/%m/%Y')] for c in qs],
    },
    'orders': {
        'title': 'Rapport des commandes',
        'headers': ['Numéro', 'Client', 'Statut', 'Priorité', 'Date', 'Montant'],
        'rows': lambda qs: [[o.number, o.customer.display_name, o.get_status_display(), o.get_priority_display(), o.date.strftime('%d/%m/%Y'), f'{o.total:.2f}'] for o in qs],
    },
    'invoices': {
        'title': 'Rapport des factures',
        'headers': ['Numéro', 'Client', 'Statut', 'Émission', 'Total', 'Payé', 'Solde'],
        'rows': lambda qs: [[i.number, i.customer.display_name, i.get_status_display(), i.issue_date.strftime('%d/%m/%Y'), f'{i.total:.2f}', f'{i.paid_amount:.2f}', f'{i.balance:.2f}'] for i in qs],
    },
    'payments': {
        'title': 'Rapport des paiements',
        'headers': ['Numéro', 'Facture', 'Client', 'Mode', 'Date', 'Montant'],
        'rows': lambda qs: [[p.number, p.invoice.number, p.customer.display_name, p.get_method_display(), p.date.strftime('%d/%m/%Y'), f'{p.amount:.2f}'] for p in qs],
    },
    'stock': {
        'title': 'Rapport des stocks',
        'headers': ['Article', 'Référence', 'Catégorie', 'Quantité', 'Stock min', 'Valeur'],
        'rows': lambda qs: [[i.name, i.sku, i.get_category_display(), f'{i.quantity}', f'{i.min_quantity}', f'{i.stock_value():.2f}'] for i in qs],
    },
    'production': {
        'title': 'Rapport de production',
        'headers': ['Commande', 'Étape', 'Statut', 'Opérateur', 'Début', 'Fin'],
        'rows': lambda qs: [[s.order.number, s.get_step_type_display(), s.get_status_display(), s.operator.username if s.operator else '', s.start_date.strftime('%d/%m/%Y %H:%M') if s.start_date else '', s.end_date.strftime('%d/%m/%Y %H:%M') if s.end_date else ''] for s in qs],
    },
    'deliveries': {
        'title': 'Rapport des livraisons',
        'headers': ['Numéro', 'Commande', 'Client', 'Livreur', 'Date', 'Statut'],
        'rows': lambda qs: [[d.number, d.order.number, d.customer.display_name, d.deliverer.username if d.deliverer else '', d.date.strftime('%d/%m/%Y'), d.get_status_display()] for d in qs],
    },
}


def get_report_queryset(report):
    from apps.customers.models import Customer
    from apps.deliveries.models import Delivery
    from apps.inventory.models import InventoryItem
    from apps.invoices.models import Invoice
    from apps.orders.models import Order
    from apps.payments.models import Payment
    from apps.production.models import ProductionStep
    models_map = {
        'customers': Customer.objects.all(),
        'orders': Order.objects.all(),
        'invoices': Invoice.objects.all(),
        'payments': Payment.objects.select_related('invoice', 'customer'),
        'stock': InventoryItem.objects.all(),
        'production': ProductionStep.objects.select_related('order', 'operator'),
        'deliveries': Delivery.objects.select_related('order', 'customer'),
    }
    return models_map[report]


@login_required
def reports_index(request):
    return render(request, 'reports/index.html', {'reports': REPORT_NAMES})


@login_required
def report_csv(request, report):
    if report not in REPORT_META:
        from django.http import Http404
        raise Http404
    meta = REPORT_META[report]
    qs = get_report_queryset(report)
    response = HttpResponse(content_type='text/csv')
    response['Content-Disposition'] = f'attachment; filename="{report}.csv"'
    writer = csv.writer(response)
    writer.writerow(meta['headers'])
    for row in meta['rows'](qs):
        writer.writerow(row)
    return response


@login_required
def report_pdf(request, report):
    if report not in REPORT_META:
        from django.http import Http404
        raise Http404
    meta = REPORT_META[report]
    qs = get_report_queryset(report)
    data = list(meta['rows'](qs))
    context = {
        'title': meta['title'],
        'headers': meta['headers'],
        'rows': data,
        'company': CompanySettings.get(),
        'generated': 'today',
    }
    return render_pdf(request, 'reports/pdf.html', context, f'{report}.pdf')
