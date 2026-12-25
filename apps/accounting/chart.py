"""Starting chart of accounts (SYSCOHADA numbering). It is a working basis for
management: an accountant must validate it before any statutory use."""
from .models import Account

BASE = {
    '101': ('Capital', 'equity'), '108': ("Compte de l'exploitant", 'equity'), '121': ('Report à nouveau', 'equity'),
    '16': ('Dettes financières', 'liability'), '164': ('Emprunts', 'liability'),
    '213': ('Logiciels et sites internet', 'asset'), '244': ('Matériel et mobilier', 'asset'),
    '401': ('Fournisseurs', 'liability'), '411': ('Clients', 'asset'), '419': ('Clients, avances reçues', 'liability'),
    '422': ('Personnel, rémunérations dues', 'liability'), '427': ('Personnel, autres retenues', 'liability'),
    '431': ('Organismes sociaux', 'liability'), '443': ('État, TVA facturée', 'liability'),
    '445': ('État, TVA récupérable', 'asset'), '447': ('État, impôts retenus à la source', 'liability'),
    '471': ("Compte d'attente", 'asset'), '521': ('Banques', 'asset'), '5218': ('Monnaie électronique', 'asset'),
    '571': ('Caisse', 'asset'),
    '618': ('Transports', 'expense'), '622': ('Locations et charges locatives', 'expense'),
    '624': ('Entretien, réparations et maintenance', 'expense'),
    '625': ('Publicité et relations publiques', 'expense'),
    '628': ('Télécommunications et charges diverses', 'expense'), '631': ('Frais bancaires', 'expense'),
    '632': ("Honoraires et prestations d'intermédiaires", 'expense'), '633': ('Frais de formation', 'expense'),
    '641': ('Impôts et taxes', 'expense'), '658': ('Charges diverses', 'expense'),
    '661': ('Rémunérations du personnel', 'expense'), '676': ('Pertes de change', 'expense'),
    '681': ("Dotations aux amortissements", 'expense'),
    '706': ('Prestations de services', 'income'), '7061': ('Abonnements logiciels', 'income'),
    '7062': ('Formations', 'income'), '741': ("Subventions d'exploitation", 'income'),
    '752': ('Dons et libéralités', 'income'), '758': ('Produits divers', 'income'),
    '771': ('Autres produits', 'income'), '776': ('Gains de change', 'income'),
}
LIABILITY = ('16', '17', '18', '19', '40', '42', '43', '44')


def guess_type(code):
    if code[0] == '1':
        return 'liability' if code.startswith(LIABILITY) else 'equity'
    if code[0] == '4':
        return 'liability' if code.startswith(LIABILITY) else 'asset'
    return {'6': 'expense', '7': 'income'}.get(code[0], 'asset')


def ensure_chart():
    known = set(Account.objects.values_list('code', flat=True))
    Account.objects.bulk_create([Account(code=c, name=n, account_type=t) for c, (n, t) in BASE.items()
                                 if c not in known])


def account(code, name=''):
    """Documents carry an account number; an unknown one opens its account."""
    code = (code or '').strip() or '471'
    label, kind = BASE.get(code, (name or f'Compte {code}', guess_type(code)))
    return Account.objects.get_or_create(code=code, defaults={'name': label, 'account_type': kind})[0]
