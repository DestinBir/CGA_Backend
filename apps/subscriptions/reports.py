from collections import defaultdict
from decimal import Decimal

from django.db.models import Sum

from apps.accounting.services import to_base
from apps.reporting.definitions import Chart, Result, Table, report

from .models import Subscription, SubscriptionInvoice, SubscriptionPayment


def _usd(amount, currency, on, missing):
    try:
        return to_base(amount, currency, on)
    except Exception:
        missing.add(currency)
        return Decimal('0')


@report('subscription-revenue', "Revenus d'abonnement", 'subscriptions', icon='fa-repeat',
        description='Récurrent mensuel, facturé et encaissé par produit.')
def revenue(start, end, params):
    missing, products = set(), defaultdict(lambda: {'entity': '', 'live': 0, 'mrr': Decimal(0), 'billed': Decimal(0), 'paid': Decimal(0)})
    months = defaultdict(lambda: defaultdict(Decimal))

    def row(product):
        products[product.name]['entity'] = product.entity_label
        return products[product.name]
    for s in Subscription.objects.filter(status__in=Subscription.LIVE).select_related('plan__product'):
        item = row(s.plan.product)
        item['live'] += 1
        item['mrr'] += _usd(s.monthly_value, s.plan.currency, end, missing)
    for i in SubscriptionInvoice.objects.filter(issued_on__range=(start, end)).exclude(status='cancelled').select_related('subscription__plan__product'):
        row(i.subscription.plan.product)['billed'] += _usd(i.amount, i.currency, i.issued_on, missing)
    for p in SubscriptionPayment.objects.filter(date__range=(start, end)).select_related('invoice__subscription__plan__product'):
        product = p.invoice.subscription.plan.product
        value = _usd(p.amount, p.invoice.currency, p.date, missing)
        row(product)['paid'] += value
        months[p.date.strftime('%Y-%m')][product.name] += value
    names, labels = sorted(products), sorted(months)
    rows = [[n, products[n]['entity'], products[n]['live'], products[n]['mrr'], products[n]['billed'], products[n]['paid']] for n in names]
    shown = sorted(names, key=lambda n: -products[n]['paid'])[:8]
    return Result(
        figures=[('Revenu récurrent mensuel', sum((r[3] for r in rows), Decimal(0)), 'USD'), ('Abonnements actifs', sum(r[2] for r in rows), ''),
                 ('Facturé', sum((r[4] for r in rows), Decimal(0)), 'USD'), ('Encaissé', sum((r[5] for r in rows), Decimal(0)), 'USD')],
        charts=[Chart('Encaissements par mois', labels, [(n, [months[m][n] for m in labels]) for n in shown], unit='USD')],
        tables=[Table('Par produit', ['Produit', 'Entité', 'Abonnements', 'Récurrent mensuel', 'Facturé', 'Encaissé'], rows)],
        warnings=[f'Aucun taux de change {c} : ces montants comptent pour zéro.' for c in missing],
        notes=['Les produits portés par une entité distincte sont affichés pour le suivi ; ils ne figurent pas dans les comptes de CGA.'])


@report('subscription-status', 'État des abonnements', 'subscriptions', icon='fa-heart-pulse', description='Statuts, résiliations et impayés.')
def status(start, end, params):
    labels = dict(Subscription.STATUS)
    counts = {key: Subscription.objects.filter(status=key).count() for key in labels}
    cancelled = Subscription.objects.filter(cancelled_at__date__range=(start, end)).select_related('customer', 'plan__product')
    late = [i for i in SubscriptionInvoice.objects.filter(status__in=('open', 'partial'), due_date__lt=end).select_related('subscription__customer', 'subscription__plan')]
    return Result(
        figures=[('Actifs', counts['active'], ''), ('Impayés', counts['past_due'] + counts['suspended'], ''), ('Résiliations', cancelled.count(), 'sur la période')],
        charts=[Chart('Abonnements par statut', list(labels.values()), [('Abonnements', list(counts.values()))])],
        tables=[Table('Résiliations', ['Abonné', 'Formule', 'Date', 'Motif'], [[str(s.customer), str(s.plan), s.cancelled_at, s.cancel_reason] for s in cancelled]),
                Table('Factures échues', ['Facture', 'Abonné', 'Échéance', 'Reste dû', 'Devise'],
                      [[i.number, str(i.subscription.customer), i.due_date, i.outstanding, i.currency] for i in late])])
