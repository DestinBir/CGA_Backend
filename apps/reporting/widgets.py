"""Dashboard widgets. Each reads live records for the chosen period, belongs to
the permissions that open it, and links to the page behind the figure."""
from collections import OrderedDict
from dataclasses import dataclass, field
from datetime import timedelta
from decimal import Decimal
from typing import Callable

from django.db.models import Count, Exists, OuterRef, Q, Sum
from django.db.models.functions import TruncMonth
from django.urls import reverse
from django.utils import timezone

from apps.access.services import can
from apps.erp import agenda
from apps.erp.resource import get_resource

from .definitions import REPORTS, Chart
from .periods import month_end

EXECUTIVE = 'dashboard.view_executive'
ZERO = Decimal(0)


@dataclass
class Period:
    start: object
    end: object

    @property
    def query(self):
        return f'?period=custom&start={self.start}&end={self.end}'


@dataclass
class Widget:
    slug: str
    title: str
    kind: str                       # stat, chart or list
    codes: tuple
    build: Callable                 # build(user, period) -> dict, or None to hide it
    icon: str = 'fa-chart-simple'

    def allowed(self, user):
        return any(can(user, code) for code in self.codes)


@dataclass
class Shown:
    widget: Widget
    data: dict = field(default_factory=dict)


WIDGETS: 'OrderedDict[str, Widget]' = OrderedDict()


def widget(slug, title, kind, *codes, icon='fa-chart-simple'):
    def register(build):
        WIDGETS[slug] = Widget(slug, title, kind, codes, build, icon)
        return build
    return register


def records(user, module, slug, **filters):
    """Link to a filtered list, only for people who can open it."""
    resource = get_resource(module, slug)
    if resource is None or not resource.is_reachable(user):
        return ''
    query = '&'.join(f'{k}={v}' for k, v in filters.items())
    return resource.url() + (f'?{query}' if query else '')


def report_url(user, slug, period):
    report = REPORTS.get(slug)
    return reverse('reporting:detail', args=[slug]) + period.query if report and can(user, report.view_code) else ''


# ---------------------------------------------------------------- figures

@widget('employees', 'Employés', 'stat', 'hr.view_employee', EXECUTIVE, icon='fa-address-card')
def employees(user, period):
    from apps.hr.models import Employee
    rows = Employee.objects.filter(left_on=None)
    joined = rows.filter(hired_on__range=(period.start, period.end)).count()
    return {'value': rows.count(), 'hint': f'{joined} arrivée(s) sur la période', 'url': records(user, 'hr', 'employees')}


@widget('active-projects', 'Projets actifs', 'stat', 'projects.view_project', EXECUTIVE, icon='fa-diagram-project')
def active_projects(user, period):
    from apps.projects.models import Project
    rows = Project.objects.all() if can(user, EXECUTIVE) else get_resource('projects', 'projects').visible(user)
    active = rows.filter(status='active')
    late = active.filter(deadline__lt=timezone.localdate()).count()
    return {'value': active.count(), 'hint': f'{late} en retard' if late else 'aucun en retard', 'alert': bool(late),
            'url': records(user, 'projects', 'projects', status='active')}


@widget('applications', 'Candidatures en attente', 'stat', 'recruitment.view_application', 'crm.manage_crm', EXECUTIVE, icon='fa-users-viewfinder')
def applications(user, period):
    from apps.website.models import JobApplication
    waiting = JobApplication.objects.filter(status__in=('new', 'screening', 'interview'))
    received = JobApplication.objects.filter(created_at__date__range=(period.start, period.end)).count()
    return {'value': waiting.count(), 'hint': f'{received} reçue(s) sur la période',
            'url': records(user, 'recruitment', 'candidates') or (reverse('dashboard:job_applications') if can(user, 'crm.manage_crm') else '')}


@widget('internships', 'Stagiaires actifs', 'stat', 'internships.view_intern', 'internships.manage_internships', EXECUTIVE, icon='fa-graduation-cap')
def internships(user, period):
    from apps.internships.models import Intern
    today = timezone.localdate()
    active = Intern.objects.filter(status='active')
    ending = active.filter(end_date__range=(today, today + timedelta(days=30))).count()
    return {'value': active.count(), 'hint': f'{ending} fin(s) de stage sous 30 jours', 'url': records(user, 'internships', 'interns', status='active')}


@widget('clients', 'Clients actifs', 'stat', 'crm.view_client', 'crm.manage_crm', EXECUTIVE, icon='fa-users')
def clients(user, period):
    from apps.clients.models import Client
    new = Client.objects.filter(created_at__date__range=(period.start, period.end)).count()
    return {'value': Client.objects.filter(status='active').count(), 'hint': f'{new} nouveau(x) sur la période', 'url': records(user, 'crm', 'clients', status='active')}


@widget('products', 'Produits SaaS', 'stat', 'products.view_product', EXECUTIVE, icon='fa-cubes')
def products(user, period):
    from apps.products.models import Product
    live = Product.objects.filter(lifecycle='production').count()
    return {'value': Product.objects.count(), 'hint': f'{live} en production', 'url': records(user, 'products', 'products')}


FINANCE = ('reporting.view_finance', 'finance.manage_finance', EXECUTIVE)


@widget('income', 'Produits', 'stat', *FINANCE, icon='fa-arrow-trend-up')
def income(user, period):
    return _result(user, period, 'income', 'Factures et autres produits, en USD')


@widget('expenditure', 'Charges', 'stat', *FINANCE, icon='fa-arrow-trend-down')
def expenditure(user, period):
    return _result(user, period, 'expense', 'Dépenses, fournisseurs et paie, en USD')


def _result(user, period, kind, hint):
    from apps.accounting.statements import monthly_result
    total = sum((row[kind] for row in monthly_result(period.start, period.end).values()), ZERO)
    return {'value': total, 'hint': hint, 'url': report_url(user, 'profit-and-loss', period)}


@widget('cash-flow', 'Flux net de trésorerie', 'stat', *FINANCE, icon='fa-money-bill-transfer')
def cash_flow(user, period):
    from apps.accounting.statements import cash_flow as statement
    data = statement(period.start, period.end)
    from apps.erp.templatetags.erp import money
    return {'value': data['net'], 'hint': f"Trésorerie en fin de période : {money(data['closing'])} USD", 'alert': data['net'] < 0,
            'url': report_url(user, 'cash-flow', period)}


@widget('receivables', 'Factures à encaisser', 'stat', *FINANCE, icon='fa-file-invoice-dollar')
def receivables(user, period):
    from apps.accounting.statements import receivables as statement
    data = statement(timezone.localdate())
    late = data['total'] - (data['totals'][0] if data['totals'] else ZERO)
    from apps.erp.templatetags.erp import money
    return {'value': data['total'], 'hint': f'{money(late)} USD échus', 'alert': late > 0,
            'url': report_url(user, 'receivables', period) or (reverse('dashboard:invoice_list') if can(user, 'finance.manage_finance') else '')}


@widget('subscription-revenue', 'Revenu récurrent mensuel', 'stat', 'reporting.view_subscriptions', EXECUTIVE, icon='fa-repeat')
def subscription_revenue(user, period):
    result = REPORTS['subscription-revenue'].build(period.start, period.end, {})
    return {'value': result.figures[0][1], 'hint': f'{result.figures[1][1]} abonnement(s) actif(s), en USD', 'url': report_url(user, 'subscription-revenue', period)}


# ---------------------------------------------------------------- charts

def _year(period):
    """Trends need context: twelve months up to the end of the period."""
    end = month_end(period.end)
    start = end.replace(day=1)
    for _ in range(11):
        start = (start - timedelta(days=1)).replace(day=1)
    return start, end


@widget('financial-trend', 'Produits et charges par mois', 'chart', *FINANCE, icon='fa-chart-column')
def financial_trend(user, period):
    from apps.accounting.statements import monthly_result
    months = monthly_result(*_year(period))
    return {'chart': Chart('Produits et charges par mois', [f'{m:%m/%y}' for m in months],
                           [('Produits', [r['income'] for r in months.values()]), ('Charges', [r['expense'] for r in months.values()])], unit='USD'),
            'url': report_url(user, 'profit-and-loss', period)}


@widget('cash-trend', 'Encaissements mensuels', 'chart', *FINANCE, icon='fa-chart-line')
def cash_trend(user, period):
    from apps.accounting.models import JournalLine
    from apps.accounting.statements import CASH, lines
    start, end = _year(period)
    # A transfer between two cash accounts is neither a receipt nor a payment.
    elsewhere = JournalLine.objects.filter(entry=OuterRef('entry')).exclude(account__code__startswith=CASH)
    rows = lines(start, end, account__code__startswith=CASH).order_by().filter(Exists(elsewhere)).annotate(
        month=TruncMonth('entry__date')).values('month').annotate(received=Sum('base_debit'), paid=Sum('base_credit'))
    found = {row['month']: row for row in rows}
    months, current = [], start
    while current <= end:
        months.append(current)
        current = (current + timedelta(days=32)).replace(day=1)
    pick = lambda key: [found.get(m, {}).get(key) or ZERO for m in months]
    return {'chart': Chart('Encaissements mensuels', [f'{m:%m/%y}' for m in months], [('Encaissé', pick('received')), ('Décaissé', pick('paid'))],
                           kind='line', unit='USD'), 'url': report_url(user, 'cash-flow', period)}


@widget('pipeline', 'Pipeline commercial', 'chart', 'reporting.view_crm', EXECUTIVE, icon='fa-filter-circle-dollar')
def pipeline(user, period):
    result = REPORTS['sales-pipeline'].build(period.start, period.end, {})
    return {'chart': result.charts[0], 'url': report_url(user, 'sales-pipeline', period)}


# ---------------------------------------------------------------- lists

@widget('approvals', 'À approuver', 'list', '*', icon='fa-stamp')
def approvals(user, period):
    rows = [{'title': a['resource'].label_plural, 'meta': 'en attente de votre décision', 'badge': a['count'], 'tone': 'amber', 'url': a['url']}
            for a in agenda.approvals(user)]
    return {'rows': rows, 'empty': 'Rien n’attend votre décision.', 'url': reverse('erp:agenda')}


@widget('deadlines', 'Prochaines échéances', 'list', '*', icon='fa-calendar-day')
def deadlines(user, period):
    today = timezone.localdate()
    rows = [{'title': str(d.object), 'meta': f'{d.label} · {d.on:%d/%m/%Y}', 'url': d.url,
             'badge': 'En retard' if d.on < today else 'Aujourd’hui' if d.on == today else f'{(d.on - today).days} j',
             'tone': 'red' if d.on < today else 'amber' if (d.on - today).days < 4 else 'slate'}
            for d in agenda.deadlines(today - timedelta(days=30), today + timedelta(days=30), user, limit=7)]
    return {'rows': rows, 'empty': 'Aucune échéance dans les 30 jours.', 'url': reverse('erp:agenda')}


@widget('project-performance', 'Performance des projets', 'list', 'projects.view_project', EXECUTIVE, icon='fa-gauge-high')
def project_performance(user, period):
    today = timezone.localdate()
    resource = get_resource('projects', 'projects')
    from apps.projects.models import Project
    rows = (Project.objects.all() if can(user, EXECUTIVE) else resource.visible(user)).filter(status__in=('active', 'on_hold', 'review')).select_related('client')
    rows = Project.objects.filter(pk__in=rows.values('pk')).select_related('client').annotate(
        late_tasks=Count('tasks', filter=Q(tasks__due_date__lt=today) & ~Q(tasks__status='done'))).order_by('deadline')[:6]
    reachable = resource.is_reachable(user)
    return {'rows': [{'title': p.name, 'meta': f'{p.client.name} · échéance {p.deadline:%d/%m/%Y}' + (f' · {p.late_tasks} tâche(s) en retard' if p.late_tasks else ''),
                      'progress': p.progress_percent, 'badge': 'En retard' if p.deadline < today else '', 'tone': 'red',
                      'url': resource.url('detail', p.pk) if reachable else ''} for p in rows],
            'empty': 'Aucun projet en cours.', 'url': report_url(user, 'project-performance', period)}


@widget('activity', 'Activité récente', 'list', '*', icon='fa-clock-rotate-left')
def activity(user, period):
    from apps.access.models import AuditLog
    from apps.work.models import ProjectActivity
    inside = {'created_at__date__range': (period.start, period.end)}
    if can(user, 'access.view_audit'):
        labels = {'create': 'a créé', 'update': 'a modifié', 'delete': 'a supprimé', 'export': 'a exporté'}
        entries = AuditLog.objects.filter(**inside).exclude(action='superuser.sensitive')[:7]
        return {'rows': [{'title': e.object_repr or e.action, 'meta': f"{e.actor_label} {labels.get(e.action, e.action)} · {timezone.localtime(e.created_at):%d/%m %H:%M}", 'url': ''}
                         for e in entries], 'empty': 'Aucune activité sur la période.', 'url': records(user, 'access', 'audit')}
    projects = get_resource('projects', 'projects')
    if not projects.is_reachable(user):
        return None
    entries = ProjectActivity.objects.filter(project__in=projects.visible(user), **inside).select_related('project', 'actor')[:7]
    return {'rows': [{'title': e.summary, 'meta': f'{e.project.name} · {timezone.localtime(e.created_at):%d/%m %H:%M}', 'url': projects.url('detail', e.project_id)}
                     for e in entries], 'empty': 'Aucune activité sur la période.', 'url': ''}


@widget('messages', 'Nouveaux messages du site', 'list', 'crm.manage_crm', icon='fa-inbox')
def site_messages(user, period):
    from apps.website.models import Contact
    rows = Contact.objects.filter(status='new').order_by('-created_at')
    return {'rows': [{'title': m.name, 'meta': f'{m.subject} · {timezone.localtime(m.created_at):%d/%m/%Y}', 'url': reverse('dashboard:contact_detail', args=[m.pk])}
                     for m in rows[:5]], 'empty': 'Aucun nouveau message.', 'url': reverse('dashboard:contact_list')}


# ---------------------------------------------------------------- layout

def available(user):
    return [w for w in WIDGETS.values() if '*' in w.codes or w.allowed(user)]


def chosen(user):
    """Available widgets in the person's order. Newly granted ones appear at the end."""
    from .models import DashboardLayout
    options = OrderedDict((w.slug, w) for w in available(user))
    layout = DashboardLayout.objects.filter(user=user).first()
    if layout is None:
        return list(options.values()), []
    order = [item for item in layout.widgets if item.get('slug') in options]
    known = {item['slug'] for item in order}
    shown = [options[i['slug']] for i in order if i.get('on')] + [w for s, w in options.items() if s not in known]
    return shown, [options[i['slug']] for i in order if not i.get('on')]


def build(user, period):
    shown, hidden = chosen(user)
    result = {'stat': [], 'chart': [], 'list': []}
    for item in shown:
        data = item.build(user, period)
        if data is not None:
            result[item.kind].append(Shown(item, data))
    return result, shown, hidden
