from apps.reporting.definitions import Chart, Result, Table, report
from apps.website.models import Newsletter, NewsletterSubscription


@report('campaign-results', 'Résultats des campagnes', 'communications', icon='fa-envelope-open-text', description='Livraison, erreurs et désabonnements.')
def campaigns(start, end, params):
    sent = Newsletter.objects.filter(sent_at__date__range=(start, end)).order_by('sent_at')
    rows = [[n.title, n.sent_at, n.recipient_count, n.sent_count, n.failed_count, n.bounced_count, n.unsubscribed_count] for n in sent]
    people = NewsletterSubscription.objects
    return Result(
        figures=[('Abonnés actifs', people.filter(status='active').count(), 'aujourd’hui'), ('Nouveaux', people.filter(subscribed_at__date__range=(start, end)).count(), 'sur la période'),
                 ('Désabonnements', people.filter(unsubscribed_at__date__range=(start, end)).count(), 'sur la période'), ('Messages livrés', sum(r[3] for r in rows), '')],
        charts=[Chart('Livraison par campagne', [r[0] for r in rows], [('Livrés', [r[3] for r in rows]), ('En erreur', [r[4] + r[5] for r in rows])])],
        tables=[Table('Campagnes', ['Campagne', 'Envoyée le', 'Destinataires', 'Livrés', 'Échecs', 'Rebonds', 'Désabonnements'], rows)],
        notes=["Les ouvertures et les clics ne sont pas suivis : cela demanderait de pister chaque destinataire."])
