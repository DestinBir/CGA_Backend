from django.db.models import Count, Q

from apps.reporting.definitions import Chart, Result, Table, report

from .models import Maintenance, Product


@report('product-portfolio', 'Portefeuille de produits', 'products', icon='fa-cubes', description='Étapes, versions, incidents et abonnés.')
def portfolio(start, end, params):
    products = Product.objects.annotate(
        released=Count('releases', filter=Q(releases__released_at__date__range=(start, end)), distinct=True),
        incidents=Count('maintenances', filter=Q(maintenances__kind='incident', maintenances__starts_at__date__range=(start, end)), distinct=True),
        subscribers=Count('plans__subscriptions', filter=Q(plans__subscriptions__status__in=('trial', 'active', 'past_due')), distinct=True))
    labels = dict(Product.LIFECYCLE)
    counts = {k: sum(p.lifecycle == k for p in products) for k in labels}
    works = Maintenance.objects.filter(starts_at__date__range=(start, end)).select_related('product')
    return Result(
        figures=[('Produits', len(products), ''), ('En production', counts['production'] + counts['maintenance'], ''),
                 ('Incidents', sum(p.incidents for p in products), 'sur la période')],
        charts=[Chart('Produits par étape', list(labels.values()), [('Produits', list(counts.values()))])],
        tables=[Table('Produits', ['Produit', 'Entité', 'Étape', 'Version', 'Versions publiées', 'Incidents', 'Abonnés'],
                      [[p.name, p.entity_label, p.get_lifecycle_display(), str(p.current_version.version if p.current_version else '—'), p.released, p.incidents, p.subscribers] for p in products]),
                Table('Maintenances', ['Objet', 'Produit', 'Type', 'Statut', 'Début', 'Durée (h)'],
                      [[m.title, str(m.product), m.get_kind_display(), m.get_status_display(), m.starts_at, m.downtime_hours] for m in works])])
