from django import forms
from django.db.models import Q
from django.utils import timezone

from apps.reporting.definitions import Chart, Result, Table, report

from . import documents, statements
from .models import Account, Budget


def _month(day):
    return day.strftime('%m/%Y')


def _account_params():
    return {'account': forms.ModelChoiceField(Account.objects.all(), label='Compte', required=False)}


@report('trial-balance', 'Balance générale', 'finance', icon='fa-scale-balanced',
        description='Mouvements et soldes de tous les comptes.')
def trial_balance(start, end, params):
    rows, totals = statements.trial_balance(start, end)
    return Result(
        figures=[('Total débit', totals['debit'], 'USD'), ('Total crédit', totals['credit'], 'USD'),
                 ('Écart', totals['debit'] - totals['credit'], 'doit être nul')],
        tables=[Table('Comptes', ['Numéro', 'Intitulé', 'Ouverture', 'Débit', 'Crédit', 'Solde débiteur', 'Solde créditeur'],
                      [[r['account'].code, r['account'].name, r['opening'], r['debit'], r['credit'], r['closing_debit'],
                        r['closing_credit']] for r in rows],
                      ['', 'Total', '', totals['debit'], totals['credit'], totals['closing_debit'], totals['closing_credit']])],
        warnings=[] if totals['balanced'] else ['La balance n’est pas équilibrée : contrôlez les écritures.'])


@report('profit-and-loss', 'Compte de résultat', 'finance', icon='fa-chart-line',
        description='Produits, charges et résultat de la période.')
def profit_and_loss(start, end, params):
    data = statements.profit_and_loss(start, end)
    months = statements.monthly_result(start, end)
    table = lambda title, rows, total: Table(title, ['Numéro', 'Compte', 'Montant (USD)'],
                                             [[a.code, a.name, m] for a, m in rows], ['', 'Total', total])
    return Result(
        figures=[('Produits', data['total_income'], 'USD'), ('Charges', data['total_expenses'], 'USD'),
                 ('Résultat', data['result'], 'USD')],
        charts=[Chart('Produits et charges par mois', [_month(m) for m in months],
                      [('Produits', [v['income'] for v in months.values()]),
                       ('Charges', [v['expense'] for v in months.values()])], unit='USD')],
        tables=[table('Produits', data['income'], data['total_income']),
                table('Charges', data['expenses'], data['total_expenses'])])


@report('balance-sheet', 'Bilan de gestion', 'finance', icon='fa-building-columns', dated='on',
        description='Actif, dettes et capitaux propres à la date de fin.')
def balance_sheet(start, end, params):
    data = statements.balance_sheet(end)
    table = lambda title, rows, total: Table(title, ['Numéro', 'Compte', 'Solde (USD)'],
                                             [[a.code, a.name, m] for a, m in rows], ['', 'Total', total])
    equity = table('Capitaux propres', data['equity'], data['total_equity'] + data['result'])
    equity.rows.append(['', 'Résultat cumulé non affecté', data['result']])
    return Result(
        figures=[('Actif', data['total_assets'], 'USD'), ('Dettes', data['total_liabilities'], 'USD'),
                 ('Capitaux propres', data['total_equity'] + data['result'], 'résultat inclus')],
        tables=[table('Actif', data['assets'], data['total_assets']),
                table('Dettes', data['liabilities'], data['total_liabilities']), equity],
        warnings=[] if data['balanced'] else ['Le bilan n’est pas équilibré : contrôlez les écritures.'],
        notes=['Document de gestion interne. Il ne remplace pas des états financiers établis par un comptable agréé.'])


@report('cash-flow', 'Flux de trésorerie', 'finance', icon='fa-money-bill-transfer',
        description='Entrées et sorties de caisse et de banque.')
def cash_flow(start, end, params):
    data = statements.cash_flow(start, end)
    return Result(
        figures=[('Trésorerie d’ouverture', data['opening'], 'USD'), ('Variation nette', data['net'], 'USD'),
                 ('Trésorerie de clôture', data['closing'], 'USD')],
        charts=[Chart('Entrées et sorties par nature', [s['label'] for s in data['sections']],
                      [('Entrées', [s['inflow'] for s in data['sections']]),
                       ('Sorties', [s['outflow'] for s in data['sections']])], unit='USD')],
        tables=[Table('Flux', ['Nature', 'Entrées', 'Sorties', 'Net'],
                      [[s['label'], s['inflow'], s['outflow'], s['net']] for s in data['sections']],
                      ['Total', sum(s['inflow'] for s in data['sections']), sum(s['outflow'] for s in data['sections']),
                       data['net']])],
        warnings=[] if data['reconciled'] else ['Les flux ne correspondent pas à la variation des comptes de trésorerie.'])


@report('general-ledger', 'Grand livre', 'finance', icon='fa-book', params=_account_params,
        description="Détail des mouvements d'un compte, avec solde progressif.")
def general_ledger(start, end, params):
    account = params.get('account')
    if account is None:
        return Result(notes=['Choisissez un compte pour afficher ses mouvements.'])
    data = statements.general_ledger(account, start, end)
    return Result(
        figures=[('Solde d’ouverture', data['opening'], 'USD'), ('Solde de clôture', data['closing'], 'USD')],
        tables=[Table(str(account), ['Date', 'Écriture', 'Libellé', 'Devise', 'Débit (USD)', 'Crédit (USD)', 'Solde (USD)'],
                      [[r['entry'].date, r['entry'].number, r['line'].label or r['entry'].description, r['entry'].currency,
                        r['line'].base_debit, r['line'].base_credit, r['balance']] for r in data['rows']])])


def _aging(title, party, data):
    return Result(figures=[('Total dû', data['total'], 'USD'), ('Dont échu', data['total'] - data['totals'][0], 'USD')],
                  charts=[Chart('Montants par ancienneté', data['headers'], [(title, data['totals'])], unit='USD')],
                  tables=[Table(title, [party, *data['headers'], 'Total'], [[p, *v, t] for p, v, t in data['rows']],
                                ['Total', *data['totals'], data['total']])])


@report('receivables', 'Créances clients par ancienneté', 'finance', icon='fa-hand-holding-dollar', dated='on',
        description='Factures clients non soldées aujourd’hui.')
def receivables(start, end, params):
    return _aging('Créances', 'Client', statements.receivables(timezone.localdate()))


@report('payables', 'Dettes fournisseurs par ancienneté', 'finance', icon='fa-file-invoice', dated='on',
        description='Factures fournisseurs restant à payer aujourd’hui.')
def payables(start, end, params):
    return _aging('Dettes', 'Fournisseur', statements.payables(timezone.localdate()))


@report('budget-tracking', 'Suivi budgétaire', 'finance', icon='fa-bullseye',
        description='Prévu, réalisé et disponible par budget.')
def budget_tracking(start, end, params):
    budgets = Budget.objects.filter(Q(status='approved') | Q(status='closed'), start_date__lte=end, end_date__gte=start)
    rows = [[b.name, str(b.project or b.department or 'Entreprise'), b.planned, b.spent, b.planned - b.spent, b.consumption]
            for b in budgets]
    over = [r[0] for r in rows if r[4] < 0]
    return Result(
        figures=[('Budgété', sum(r[2] for r in rows), 'USD'), ('Réalisé', sum(r[3] for r in rows), 'USD')],
        charts=[Chart('Prévu et réalisé', [r[0] for r in rows], [('Prévu', [r[2] for r in rows]), ('Réalisé', [r[3] for r in rows])],
                      kind='hbar', unit='USD')],
        tables=[Table('Budgets', ['Budget', 'Périmètre', 'Prévu', 'Réalisé', 'Disponible', 'Consommé (%)'], rows)],
        warnings=[f'Budget dépassé : {name}.' for name in over])


@report('project-profitability', 'Rentabilité des projets', 'finance', icon='fa-diagram-project',
        description='Produits et charges imputés à chaque projet.')
def project_profitability(start, end, params):
    from apps.projects.models import Project
    rows = []
    for project in Project.objects.filter(journal_lines__isnull=False).distinct():
        data = statements.profit_and_loss(start, end, project=project)
        if data['total_income'] or data['total_expenses']:
            rows.append([project.name, data['total_income'], data['total_expenses'], data['result']])
    rows.sort(key=lambda r: -r[3])
    return Result(
        figures=[('Marge des projets', sum(r[3] for r in rows), 'USD')],
        charts=[Chart('Marge par projet', [r[0] for r in rows[:12]], [('Marge', [r[3] for r in rows[:12]])], kind='hbar', unit='USD')],
        tables=[Table('Projets', ['Projet', 'Produits', 'Charges', 'Marge'], rows)],
        notes=['Seules les opérations rattachées à un projet sont comptées ; le temps passé n’est pas valorisé.'])


@report('ledger-reconciliation', 'Rapprochement documents / grand livre', 'finance', icon='fa-code-compare', dated='on',
        description='Vérifie que chaque facture, paiement et dépense est comptabilisé.')
def reconciliation(start, end, params):
    gaps = documents.discrepancies()
    return Result(
        figures=[('Documents en écart', len(gaps), 'doit être nul')],
        tables=[Table('Écarts', ['Type', 'Document', 'Constat'],
                      [[str(d._meta.verbose_name), str(d), why] for d, why in gaps])],
        warnings=['Certains documents ne correspondent pas au grand livre. La tâche nocturne les reprend ; '
                  'si l’écart persiste, vérifiez le taux de change et les comptes désactivés.'] if gaps else [])
