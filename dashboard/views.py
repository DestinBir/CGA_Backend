from django import forms
from django.shortcuts import render, redirect, get_object_or_404
from django.conf import settings
from django.contrib.auth.mixins import LoginRequiredMixin, UserPassesTestMixin
from django.views.generic import TemplateView, ListView, DetailView, CreateView, UpdateView, DeleteView, View
from django.urls import reverse_lazy
from django.contrib import messages
from django.db.models import Sum, Count, Q, Avg
from django.db import transaction
from django.utils import timezone
from django.http import HttpResponse
from django.template.loader import render_to_string
from django.utils.html import escape, linebreaks
from datetime import timedelta
from decimal import Decimal, ROUND_HALF_UP

from clients.models import Client
from projects.models import Project
from finance.models import Invoice, Payment, Expense, FinancialReport, ExternalTransaction, Award
from finance.models import Proforma
from services.models import Service, ServiceCarousel
from dashboard.models import Conversation, Message, Notification, TeamReportHistory

from website.models import (
    Contact, Quote, SiteSettings, Partner, Feedback, NewsletterSubscription,
    HomePage, Testimonial, Technology, PortfolioProject, LegalPage,
    Newsletter, NewsletterLog, JobApplication, JobListing,
)
from accounts.models import User
from .filters import FilterMixin
from .forms import (ClientForm, ProjectForm, InvoiceForm, PaymentForm, ExpenseForm, ProformaForm,
                    ServiceForm, ServiceCarouselForm, PartnerForm, UserCreateForm, UserUpdateForm,
                    HomePageForm, TestimonialForm, CoreTeamMemberForm, TechnologyForm,
                    PortfolioProjectForm, LegalPageForm, NewsletterForm, ManualNotificationForm,
                    ConversationForm, MessageForm, ClientProspectEmailForm,
                    NotificationForm as NotificationEditForm, AwardForm)
from core.notifications.email import (
    collect_team_report_data,
    email_backend_can_send,
    email_delivery_is_configured,
    get_core_team_recipients,
    send_email_with_template,
    send_team_report,
)
from finance.forms import (
    InvoiceForm as FinanceInvoiceForm,
    ProformaForm as FinanceProformaForm,
    InvoiceLineItemFormSet,
    ProformaLineItemFormSet,
    ExternalTransactionForm,
)
from core.status import InvoiceStatus, ProjectStatus
from core.status.enums import get_allowed_transitions
from finance.ohada import ACCOUNTING_STANDARD
from finance.services import _sum_document_totals


def _escape_pdf_text(value):
    return str(value).replace('\\', '\\\\').replace('(', '\\(').replace(')', '\\)')


def build_simple_pdf(lines, title='Document'):
    y = 780
    content_lines = ['BT', '/F1 12 Tf', '50 800 Td', f'({_escape_pdf_text(title)}) Tj']
    for line in lines:
        y -= 18
        if y < 60:
            break
        content_lines.append('T*')
        content_lines.append(f'({_escape_pdf_text(line)}) Tj')
    content_lines.append('ET')
    stream = '\n'.join(content_lines).encode('latin-1', errors='replace')

    objects = []
    objects.append(b'1 0 obj << /Type /Catalog /Pages 2 0 R >> endobj\n')
    objects.append(b'2 0 obj << /Type /Pages /Count 1 /Kids [3 0 R] >> endobj\n')
    objects.append(b'3 0 obj << /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >> endobj\n')
    objects.append(b'4 0 obj << /Length ' + str(len(stream)).encode() + b' >> stream\n' + stream + b'\nendstream endobj\n')
    objects.append(b'5 0 obj << /Type /Font /Subtype /Type1 /BaseFont /Helvetica >> endobj\n')

    result = bytearray(b'%PDF-1.4\n%\xe2\xe3\xcf\xd3\n')
    offsets = [0]
    for obj in objects:
        offsets.append(len(result))
        result.extend(obj)
    xref_offset = len(result)
    result.extend(f'xref\n0 {len(offsets)}\n'.encode())
    result.extend(b'0000000000 65535 f \n')
    for offset in offsets[1:]:
        result.extend(f'{offset:010d} 00000 n \n'.encode())
    result.extend(
        f'trailer << /Size {len(offsets)} /Root 1 0 R >>\nstartxref\n{xref_offset}\n%%EOF'.encode()
    )
    return bytes(result)


def _create_or_select_client(cleaned_data, user):
    import logging
    logger = logging.getLogger(__name__)

    if not cleaned_data.get('create_new_client'):
        client = cleaned_data.get('client')
        logger.debug('Using existing client: %s', client)
        return client

    name = (cleaned_data.get('client_name') or '').strip()
    email = (cleaned_data.get('client_email') or '').strip()
    phone = (cleaned_data.get('client_phone') or '').strip()

    logger.debug('Creating new client: name=%s email=%s', name, email)

    if email:
        client = Client.objects.filter(email__iexact=email).first()
        if client:
            if name and not client.name:
                client.name = name
            if phone and not client.phone:
                client.phone = phone
            if name and not client.contact_person:
                client.contact_person = name
            client.save(update_fields=['name', 'phone', 'contact_person'])
            logger.debug('Found existing client by email: %s', client)
            return client

    client = Client.objects.create(
        name=name,
        email=email,
        phone=phone,
        contact_person=name,
        created_by=user,
    )
    logger.debug('Created new client: %s', client)
    return client


def _sync_document_amount(document):
    document.amount = document.subtotal
    document.save(update_fields=['amount', 'updated_at'])


class DashboardAccessMixin(LoginRequiredMixin, UserPassesTestMixin):
    """Mixin pour vérifier l'accès au dashboard"""
    def test_func(self):
        return self.request.user.is_authenticated


class AdminOnlyMixin(UserPassesTestMixin):
    """Accès réservé aux administrateurs"""
    def test_func(self):
        return self.request.user.is_authenticated and self.request.user.role in {'admin', 'direction'}

    def handle_no_permission(self):
        messages.error(self.request, "Seuls les administrateurs et la direction peuvent effectuer cette action.")
        return redirect('dashboard:user_list')


class RoleRequiredMixin(UserPassesTestMixin):
    allowed_roles = ()
    permission_denied_message = "Vous n'avez pas l'autorisation d'accéder à cette section."
    permission_redirect = 'dashboard:home'

    def test_func(self):
        return self.request.user.is_authenticated and self.request.user.role in self.allowed_roles

    def handle_no_permission(self):
        messages.error(self.request, self.permission_denied_message)
        return redirect(self.permission_redirect)


class CRMAccessMixin(RoleRequiredMixin):
    allowed_roles = ('admin', 'direction', 'project_manager', 'finance', 'marketing')
    permission_denied_message = "Accès réservé aux rôles CRM, pilotage, finance ou marketing."


class ProjectAccessMixin(RoleRequiredMixin):
    allowed_roles = ('admin', 'direction', 'project_manager')
    permission_denied_message = "Accès réservé aux responsables projet, à la direction et aux administrateurs."


class FinanceAccessMixin(RoleRequiredMixin):
    allowed_roles = ('admin', 'direction', 'finance')
    permission_denied_message = "Accès réservé à la finance, à la direction et aux administrateurs."


class ServiceAccessMixin(RoleRequiredMixin):
    allowed_roles = ('admin', 'direction', 'project_manager', 'marketing')
    permission_denied_message = "Accès réservé aux rôles projet, marketing, direction ou administration."


class ContentAccessMixin(RoleRequiredMixin):
    allowed_roles = ('admin', 'direction', 'marketing')
    permission_denied_message = "Accès réservé au marketing, à la direction et aux administrateurs."


class UserManagementMixin(RoleRequiredMixin):
    allowed_roles = ('admin', 'direction')
    permission_denied_message = "Accès réservé à la direction et aux administrateurs."


class DashboardHomeView(DashboardAccessMixin, TemplateView):
    template_name = 'dashboard/dashboard.html'
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['page_title'] = 'Tableau de Bord'
        
        now = timezone.now()
        current_month = now.month
        current_year = now.year
        today = now.date()
        
        # Statistiques générales
        context['total_clients'] = Client.objects.filter(status='active').count()
        context['total_projects'] = Project.objects.count()
        context['active_projects'] = Project.objects.filter(status=ProjectStatus.ACTIVE).count()
        context['pending_invoices'] = Invoice.objects.filter(status=InvoiceStatus.SENT).count()
        context['total_revenue'] = _sum_document_totals(
            Invoice.objects.prefetch_related('line_items')
        )
        context['monthly_revenue'] = Payment.objects.filter(
            payment_date__month=current_month,
            payment_date__year=current_year
        ).aggregate(total=Sum('amount'))['total'] or 0
        context['total_partners'] = Partner.objects.count()
        context['total_services'] = Service.objects.filter(is_active=True).count()
        
        context['monthly_expenses'] = Expense.objects.filter(
            expense_date__month=current_month,
            expense_date__year=current_year
        ).aggregate(total=Sum('amount'))['total'] or 0
        
        # Projets récents
        context['recent_projects'] = Project.objects.select_related('client').all().order_by('-created_at')[:5]
        
        # Nouveaux messages
        context['new_contacts'] = Contact.objects.filter(status='new').order_by('-created_at')[:4]
        context['newsletter_subscribers'] = NewsletterSubscription.objects.filter(status='active').count()
        context['recent_newsletter_subscribers'] = NewsletterSubscription.objects.filter(status='active')[:5]
        
        # Notifications non lues
        context['unread_notifications'] = Notification.objects.filter(
            user=self.request.user,
            is_read=False
        )[:5]
        
        # Partenaires récents
        context['recent_partners'] = Partner.objects.all().order_by('-created_at')[:3]

        # Répartition des statuts projets
        context['project_status_counts'] = {
            'active': Project.objects.filter(status=ProjectStatus.ACTIVE).count(),
            'completed': Project.objects.filter(status=ProjectStatus.COMPLETED).count(),
            'on_hold': Project.objects.filter(status=ProjectStatus.ON_HOLD).count(),
        }

        # Série de revenus sur 7 jours
        revenue_labels = []
        revenue_data = []
        for days_ago in range(6, -1, -1):
            day = today - timedelta(days=days_ago)
            day_total = Payment.objects.filter(payment_date=day).aggregate(total=Sum('amount'))['total'] or Decimal('0')
            revenue_labels.append(day.strftime('%a'))
            revenue_data.append(float(day_total))
        context['revenue_chart_labels'] = revenue_labels
        context['revenue_chart_data'] = revenue_data

        # System status
        context['system_status'] = 'Opérationnel'
        context['system_status_tone'] = 'success'
        context['today'] = today
        
        # Tracking des visites (site public uniquement)
        from dashboard.models import Visite
        from dashboard.tracking import filter_public_visits

        public_visits = filter_public_visits(Visite.objects.all())
        visits_today = public_visits.filter(date_visite__date=today)
        context['visits_today'] = visits_today.count()
        context['unique_visitors_today'] = visits_today.values('session_key').distinct().count()
        context['visits_month'] = public_visits.filter(
            date_visite__month=current_month,
            date_visite__year=current_year,
        ).count()
        context['top_pages'] = public_visits.values('page_url').annotate(
            count=Count('id')
        ).order_by('-count')[:5]
        context['top_countries'] = (
            public_visits.exclude(country='')
            .values('country', 'country_code')
            .annotate(count=Count('id'))
            .order_by('-count')[:5]
        )
        context['visits_30d'] = public_visits.filter(
            date_visite__gte=now - timedelta(days=30)
        ).count()
        
        # Graphique visites 7 jours
        visit_labels = []
        visit_data = []
        for days_ago in range(6, -1, -1):
            day = today - timedelta(days=days_ago)
            day_count = public_visits.filter(date_visite__date=day).count()
            visit_labels.append(day.strftime('%a'))
            visit_data.append(day_count)
        context['visit_chart_labels'] = visit_labels
        context['visit_chart_data'] = visit_data
        
        return context


class TrafficDashboardView(ContentAccessMixin, DashboardAccessMixin, TemplateView):
    """Full website traffic section with filtering by period, page and country."""

    template_name = 'dashboard/traffic.html'
    paginate_by = 25

    @staticmethod
    def _parse_date(value):
        from datetime import date

        try:
            return date.fromisoformat(value)
        except (TypeError, ValueError):
            return None

    def _base_queryset(self):
        from dashboard.models import Visite
        from dashboard.tracking import filter_public_visits

        return filter_public_visits(Visite.objects.all())

    def _filtered_queryset(self, queryset):
        params = self.request.GET

        date_from = self._parse_date(params.get('date_from'))
        date_to = self._parse_date(params.get('date_to'))
        path = params.get('path', '').strip()
        country = params.get('country', '').strip()

        if date_from:
            queryset = queryset.filter(date_visite__date__gte=date_from)
        if date_to:
            queryset = queryset.filter(date_visite__date__lte=date_to)
        if path:
            queryset = queryset.filter(page_url__icontains=path)
        if country:
            queryset = queryset.filter(country=country)

        return queryset, {
            'date_from': date_from,
            'date_to': date_to,
            'path': path,
            'country': country,
        }

    def get_context_data(self, **kwargs):
        from datetime import timedelta

        from django.core.paginator import Paginator

        context = super().get_context_data(**kwargs)
        context['page_title'] = 'Trafic & Visites'

        now = timezone.now()
        today = now.date()
        base = self._base_queryset()
        filtered, active_filters = self._filtered_queryset(base)

        context['visits_today'] = base.filter(date_visite__date=today).count()
        context['visits_7d'] = base.filter(date_visite__gte=now - timedelta(days=7)).count()
        context['visits_30d'] = base.filter(date_visite__gte=now - timedelta(days=30)).count()
        context['visits_total'] = base.count()
        context['unique_visitors_30d'] = (
            base.filter(date_visite__gte=now - timedelta(days=30))
            .values('session_key')
            .distinct()
            .count()
        )

        context['filtered_count'] = filtered.count()
        context['filtered_unique'] = filtered.values('session_key').distinct().count()

        by_country = (
            filtered.values('country', 'country_code')
            .annotate(count=Count('id'), visitors=Count('session_key', distinct=True))
            .order_by('-count')
        )
        context['visits_by_country'] = by_country
        context['countries_count'] = (
            base.exclude(country='').values('country', 'country_code').distinct().count()
        )
        context['unknown_country_count'] = base.filter(country='').count()
        context['country_options'] = (
            base.exclude(country='')
            .values_list('country', flat=True)
            .distinct()
            .order_by('country')
        )
        context['top_pages'] = (
            filtered.values('page_url').annotate(count=Count('id')).order_by('-count')[:15]
        )

        # Chart range: selected dates when provided, otherwise the last 30 days.
        chart_end = active_filters['date_to'] or today
        chart_start = active_filters['date_from'] or (chart_end - timedelta(days=29))
        if chart_start > chart_end:
            chart_start, chart_end = chart_end, chart_start
        if (chart_end - chart_start).days > 92:
            chart_start = chart_end - timedelta(days=92)

        chart_source = base
        if active_filters['date_from']:
            chart_source = chart_source.filter(date_visite__date__gte=chart_start)
        if active_filters['date_to']:
            chart_source = chart_source.filter(date_visite__date__lte=chart_end)
        if active_filters['path']:
            chart_source = chart_source.filter(page_url__icontains=active_filters['path'])
        if active_filters['country']:
            chart_source = chart_source.filter(country=active_filters['country'])

        labels, data = [], []
        day = chart_start
        while day <= chart_end:
            labels.append(day.strftime('%d/%m'))
            data.append(chart_source.filter(date_visite__date=day).count())
            day += timedelta(days=1)
        context['chart_labels'] = labels
        context['chart_data'] = data

        paginator = Paginator(filtered.order_by('-date_visite'), self.paginate_by)
        page_obj = paginator.get_page(self.request.GET.get('page'))
        context['page_obj'] = page_obj
        context['visits'] = page_obj.object_list

        context['active_filters'] = {k: v for k, v in self.request.GET.items() if v}
        context['active_date_from'] = active_filters['date_from'].isoformat() if active_filters['date_from'] else ''
        context['active_date_to'] = active_filters['date_to'].isoformat() if active_filters['date_to'] else ''
        context['active_path'] = active_filters['path']
        context['active_country'] = active_filters['country']
        context['has_filters'] = any(active_filters.values())

        query = self.request.GET.copy()
        query.pop('page', None)
        context['filter_query'] = query.urlencode()

        return context


# ========== CLIENTS ==========

class ClientListView(CRMAccessMixin, DashboardAccessMixin, ListView):
    model = Client
    template_name = 'dashboard/clients/list.html'
    context_object_name = 'clients'
    paginate_by = 20
    
    def get_queryset(self):
        queryset = Client.objects.select_related('assigned_to').all()
        search = self.request.GET.get('search')
        if search:
            queryset = queryset.filter(
                Q(name__icontains=search) | Q(email__icontains=search)
            )
        return queryset
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['page_title'] = 'Clients'
        return context


class ClientDetailView(CRMAccessMixin, DashboardAccessMixin, DetailView):
    model = Client
    template_name = 'dashboard/clients/detail.html'
    context_object_name = 'client'
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['page_title'] = self.object.name
        context['projects'] = self.object.projects.all()
        context['invoices'] = self.object.invoices.all()
        context['payments'] = self.object.payments.all()
        context['prospect_message_form'] = ClientProspectEmailForm(initial={'assigned_to': self.object.assigned_to_id})
        return context

    def post(self, request, *args, **kwargs):
        self.object = self.get_object()
        if self.object.status != 'prospect':
            messages.error(request, 'Le message email est réservé aux prospects.')
            return redirect('dashboard:client_detail', pk=self.object.pk)

        form = ClientProspectEmailForm(request.POST)
        if not form.is_valid():
            context = self.get_context_data()
            context['prospect_message_form'] = form
            return self.render_to_response(context)

        assigned_to = form.cleaned_data['assigned_to']
        self.object.assigned_to = assigned_to
        self.object.save(update_fields=['assigned_to', 'updated_at'])

        subject = form.cleaned_data['subject'].strip()
        message = form.cleaned_data['message'].strip().replace('\n', '<br>')

        try:
            send_email_with_template(
                subject=subject,
                recipient_list=[self.object.email],
                html_message=message,
                from_email=settings.DEFAULT_FROM_EMAIL,
                sender_type='info',
            )
            messages.success(request, f'Email envoyé à {self.object.email} et assigné à {assigned_to.get_full_name() or assigned_to.username}.')
        except Exception as exc:
            messages.error(request, f"Impossible d'envoyer l'email: {exc}")

        return redirect('dashboard:client_detail', pk=self.object.pk)


class ClientCreateView(CRMAccessMixin, DashboardAccessMixin, CreateView):
    model = Client
    form_class = ClientForm
    template_name = 'dashboard/clients/form.html'
    success_url = reverse_lazy('dashboard:client_list')
    
    def form_valid(self, form):
        form.instance.created_by = self.request.user
        messages.success(self.request, 'Client créé avec succès.')
        return super().form_valid(form)
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['page_title'] = 'Nouveau Client'
        context['action'] = 'create'
        return context


class ClientUpdateView(CRMAccessMixin, DashboardAccessMixin, UpdateView):
    model = Client
    form_class = ClientForm
    template_name = 'dashboard/clients/form.html'
    success_url = reverse_lazy('dashboard:client_list')
    
    def form_valid(self, form):
        messages.success(self.request, 'Client modifié avec succès.')
        return super().form_valid(form)
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['page_title'] = 'Modifier Client'
        context['action'] = 'update'
        return context


class ClientDeleteView(CRMAccessMixin, DashboardAccessMixin, DeleteView):
    model = Client
    success_url = reverse_lazy('dashboard:client_list')
    
    def post(self, request, *args, **kwargs):
        messages.success(request, 'Client supprimé avec succès.')
        return super().post(request, *args, **kwargs)


# ========== PROJECTS ==========

class ProjectListView(ProjectAccessMixin, DashboardAccessMixin, ListView):
    model = Project
    template_name = 'dashboard/projects/list.html'
    context_object_name = 'projects'
    paginate_by = 20
    
    def get_queryset(self):
        queryset = Project.objects.select_related('client', 'service', 'project_manager')
        status = self.request.GET.get('status')
        if status:
            queryset = queryset.filter(status=status)
        return queryset
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['page_title'] = 'Projets'
        return context


class ProjectDetailView(ProjectAccessMixin, DashboardAccessMixin, DetailView):
    model = Project
    template_name = 'dashboard/projects/detail.html'
    context_object_name = 'project'
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['page_title'] = self.object.name
        context['milestones'] = self.object.milestones.all()
        context['documents'] = self.object.documents.all()
        return context


class ProjectCreateView(ProjectAccessMixin, DashboardAccessMixin, CreateView):
    model = Project
    form_class = ProjectForm
    template_name = 'dashboard/projects/form.html'
    success_url = reverse_lazy('dashboard:project_list')
    
    def form_valid(self, form):
        messages.success(self.request, 'Projet créé avec succès.')
        return super().form_valid(form)
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['page_title'] = 'Nouveau Projet'
        context['action'] = 'create'
        return context


class ProjectUpdateView(ProjectAccessMixin, DashboardAccessMixin, UpdateView):
    model = Project
    form_class = ProjectForm
    template_name = 'dashboard/projects/form.html'
    success_url = reverse_lazy('dashboard:project_list')
    
    def form_valid(self, form):
        messages.success(self.request, 'Projet modifié avec succès.')
        return super().form_valid(form)
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['page_title'] = 'Modifier Projet'
        context['action'] = 'update'
        return context


class ProjectDeleteView(ProjectAccessMixin, DashboardAccessMixin, DeleteView):
    model = Project
    success_url = reverse_lazy('dashboard:project_list')
    
    def post(self, request, *args, **kwargs):
        messages.success(request, 'Projet supprimé avec succès.')
        return super().post(request, *args, **kwargs)


# ========== FINANCE ==========

class FinanceOverviewView(FinanceAccessMixin, DashboardAccessMixin, TemplateView):
    template_name = 'dashboard/finance/overview.html'
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['page_title'] = 'Finance'
        
        today = timezone.now().date()
        
        # ========== EXTERNAL TRANSACTIONS ==========
        external_transactions = ExternalTransaction.objects.all()
        external_income_total = external_transactions.filter(transaction_type='income').aggregate(total=Sum('amount'))['total'] or 0
        external_expense_total = external_transactions.filter(transaction_type='expense').aggregate(total=Sum('amount'))['total'] or 0
        
        # ========== REVENUES ==========
        all_payments = Payment.objects.all()
        total_revenue = (all_payments.aggregate(total=Sum('amount'))['total'] or 0) + external_income_total
        recent_payments = all_payments.select_related('client').order_by('-payment_date')[:10]
        
        PAYMENT_METHOD_DISPLAY = dict(Payment.PAYMENT_METHOD)
        payment_by_method = (
            all_payments.values('payment_method')
            .annotate(total=Sum('amount'), count=Count('id'))
            .order_by('-total')
        )
        for pm in payment_by_method:
            pm['label'] = PAYMENT_METHOD_DISPLAY.get(pm['payment_method'], pm['payment_method'])
        
        # ========== EXPENSES ==========
        all_expenses = Expense.objects.all()
        total_expenses = (all_expenses.aggregate(total=Sum('amount'))['total'] or 0) + external_expense_total
        recent_expenses = all_expenses.order_by('-expense_date')[:10]
        debts = external_transactions.filter(
            category__in=['loan', 'debt', 'supplier_invoice', 'subscription'],
            status__in=['pending', 'partial'],
        )
        receivables_external = external_transactions.filter(
            category='receivable',
            status__in=['pending', 'partial'],
        )
        overdue_external_payments = [
            tx for tx in debts if tx.is_overdue
        ]
        overdue_external_receivables = [
            tx for tx in receivables_external if tx.is_overdue
        ]
        debt_amount = sum(tx.outstanding_amount for tx in debts)
        external_receivable_amount = sum(tx.outstanding_amount for tx in receivables_external)
        subscription_amount = sum(
            tx.outstanding_amount
            for tx in debts
            if tx.category == 'subscription'
        )
        supplier_debt_amount = sum(
            tx.outstanding_amount
            for tx in debts
            if tx.category == 'supplier_invoice'
        )
        
        EXPENSE_CATEGORY_DISPLAY = dict(Expense.EXPENSE_CATEGORY)
        expense_by_category = (
            all_expenses.values('category')
            .annotate(total=Sum('amount'), count=Count('id'))
            .order_by('-total')
        )
        for ec in expense_by_category:
            ec['label'] = EXPENSE_CATEGORY_DISPLAY.get(ec['category'], ec['category'])
        
        # ========== INVOICES ==========
        invoices_draft = Invoice.objects.filter(status=InvoiceStatus.DRAFT).order_by('-issue_date')
        invoices_sent = Invoice.objects.filter(status=InvoiceStatus.SENT).order_by('-issue_date')
        invoices_open = Invoice.objects.filter(status__in=[InvoiceStatus.SENT, InvoiceStatus.OVERDUE]).order_by('-issue_date')
        invoices_paid = Invoice.objects.filter(status=InvoiceStatus.PAID).order_by('-issue_date')
        invoices_canceled = Invoice.objects.filter(status=InvoiceStatus.CANCELLED).order_by('-issue_date')
        
        invoice_stats = {
            'draft': {
                'count': invoices_draft.count(),
                'amount': sum(inv.total_amount or inv.amount for inv in invoices_draft) or 0,
            },
            'sent': {
                'count': invoices_sent.count(),
                'amount': sum(inv.total_amount or inv.amount for inv in invoices_sent) or 0,
            },
            'paid': {
                'count': invoices_paid.count(),
                'amount': sum(inv.total_amount or inv.amount for inv in invoices_paid) or 0,
            },
            'canceled': {
                'count': invoices_canceled.count(),
                'amount': sum(inv.total_amount or inv.amount for inv in invoices_canceled) or 0,
            },
        }
        
        overdue_invoices = []
        for inv in invoices_open:
            if inv.due_date and (inv.status == InvoiceStatus.OVERDUE or inv.due_date < today):
                overdue_invoices.append(inv)
        
        # ========== PROFORMAS ==========
        proformas_sent = Proforma.objects.filter(status=InvoiceStatus.SENT).order_by('-issue_date')
        expired_proformas = []
        for pf in proformas_sent:
            if pf.is_expired:
                expired_proformas.append(pf)
        
        # ========== PENDING & OVERDUE ==========
        pending_amount = sum(inv.total_amount or inv.amount for inv in invoices_open)
        overdue_amount = sum(inv.total_amount or inv.amount for inv in overdue_invoices)
        
        # ========== PROFIT MARGIN ==========
        net_profit = total_revenue - total_expenses
        profit_margin = (net_profit / total_revenue * 100) if total_revenue else 0
        
        # ========== MONTHLY TRENDS ==========
        monthly_data = []
        for i in range(5, -1, -1):
            first = today.replace(day=1) - timedelta(days=30 * i)
            last = (first + timedelta(days=35)).replace(day=1) - timedelta(days=1)
            month_label = first.strftime('%m/%y')
            rev = (all_payments.filter(payment_date__gte=first, payment_date__lte=last)
                   .aggregate(total=Sum('amount'))['total'] or 0)
            ext_inc = (external_transactions.filter(transaction_type='income', transaction_date__gte=first, transaction_date__lte=last)
                       .aggregate(total=Sum('amount'))['total'] or 0)
            exp = (all_expenses.filter(expense_date__gte=first, expense_date__lte=last)
                   .aggregate(total=Sum('amount'))['total'] or 0)
            ext_exp = (external_transactions.filter(transaction_type='expense', transaction_date__gte=first, transaction_date__lte=last)
                       .aggregate(total=Sum('amount'))['total'] or 0)
            monthly_data.append({'label': month_label, 'revenue': rev + ext_inc, 'expense': exp + ext_exp})
        
        context.update({
            'total_revenue': total_revenue,
            'total_expenses': total_expenses,
            'external_income_total': external_income_total,
            'external_expense_total': external_expense_total,
            'net_profit': net_profit,
            'profit_margin': profit_margin,
            'pending_amount': pending_amount,
            'overdue_amount': overdue_amount,
            'debt_amount': debt_amount,
            'external_receivable_amount': external_receivable_amount,
            'subscription_amount': subscription_amount,
            'supplier_debt_amount': supplier_debt_amount,
            'invoice_stats': invoice_stats,
            'proforma_stats': {
                'sent': {
                    'count': proformas_sent.count(),
                    'expired': len(expired_proformas),
                },
            },
            'expense_by_category': expense_by_category,
            'payment_by_method': payment_by_method,
            'monthly_data': monthly_data,
            'recent_payments': recent_payments,
            'recent_expenses': recent_expenses,
            'overdue_invoices': overdue_invoices[:10],
            'expired_proformas': expired_proformas[:10],
            'overdue_external_payments': overdue_external_payments[:10],
            'overdue_external_receivables': overdue_external_receivables[:10],
        })
        
        return context


class InvoiceListView(FinanceAccessMixin, DashboardAccessMixin, ListView):
    model = Invoice
    template_name = 'dashboard/finance/invoice_list.html'
    context_object_name = 'invoices'
    paginate_by = 20

    def get_queryset(self):
        queryset = Invoice.objects.select_related('client', 'project', 'created_by').prefetch_related('line_items')

        status = self.request.GET.get('status')
        if status:
            queryset = queryset.filter(status=status)

        sent = self.request.GET.get('sent')
        if sent == 'yes':
            queryset = queryset.exclude(sent_date__isnull=True)
        elif sent == 'no':
            queryset = queryset.filter(sent_date__isnull=True)

        search = self.request.GET.get('search')
        if search:
            queryset = queryset.filter(
                Q(invoice_number__icontains=search) |
                Q(client__name__icontains=search)
            )

        return queryset.order_by('-issue_date', '-created_at')
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['page_title'] = 'Factures'
        invoices = Invoice.objects.all()
        context['stats'] = {
            'total': invoices.count(),
            'paid': invoices.filter(status=InvoiceStatus.PAID).count(),
            'pending': invoices.filter(status__in=[InvoiceStatus.SENT, InvoiceStatus.OVERDUE]).count(),
            'overdue': invoices.filter(status=InvoiceStatus.OVERDUE).count(),
        }
        context['revenue'] = {
            'total': _sum_document_totals(invoices.filter(status=InvoiceStatus.PAID).prefetch_related('line_items')),
            'pending': _sum_document_totals(invoices.filter(status__in=[InvoiceStatus.SENT, InvoiceStatus.OVERDUE]).prefetch_related('line_items')),
        }
        return context


class InvoiceDetailView(FinanceAccessMixin, DashboardAccessMixin, DetailView):
    model = Invoice
    template_name = 'dashboard/finance/invoice_view.html'
    context_object_name = 'invoice'
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['page_title'] = f"Facture {self.object.invoice_number}"
        context['line_items'] = self.object.line_items.all().order_by('order', 'created_at')
        context['payments'] = self.object.payments.all().order_by('-payment_date')
        total_paid = sum(payment.amount for payment in context['payments'])
        context['payment_stats'] = {
            'total_paid': total_paid,
            'remaining': max(self.object.total_amount - total_paid, Decimal('0')),
        }
        context['allowed_statuses'] = get_allowed_transitions(InvoiceStatus, self.object.status)
        
        # Calculer les jours en retard
        if self.object.is_overdue:
            days_overdue = (timezone.now().date() - self.object.due_date).days
            context['days_overdue'] = days_overdue
        
        return context


class InvoiceCreateView(FinanceAccessMixin, DashboardAccessMixin, CreateView):
    model = Invoice
    form_class = FinanceInvoiceForm
    template_name = 'dashboard/finance/invoice_form.html'
    success_url = reverse_lazy('dashboard:invoice_list')

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        if 'formset' not in context:
            context['formset'] = InvoiceLineItemFormSet(
                self.request.POST or None,
                instance=self.object,
                prefix='lines',
            )
        context['page_title'] = 'Nouvelle Facture'
        return context
    
    def form_valid(self, form):
        import logging
        logger = logging.getLogger(__name__)

        context = self.get_context_data(form=form)
        formset = context['formset']

        logger.debug('Form cleaned_data: %s', form.cleaned_data)
        logger.debug('Formset errors: %s', formset.errors if not formset.is_valid() else 'none')
        logger.debug('Formset non_form_errors: %s', formset.non_form_errors() if not formset.is_valid() else 'none')

        if not formset.is_valid():
            logger.warning('Formset invalid: %s / %s', formset.errors, formset.non_form_errors())
            return self.render_to_response(self.get_context_data(form=form, formset=formset))

        form.instance.client = _create_or_select_client(form.cleaned_data, self.request.user)
        form.instance.project = form.cleaned_data.get('project')
        form.instance.created_by = self.request.user

        try:
            with transaction.atomic():
                self.object = form.save()
                logger.debug('Invoice saved: pk=%s number=%s', self.object.pk, self.object.invoice_number)
                formset.instance = self.object
                saved = formset.save()
                logger.debug('Line items saved: %s', saved)
                _sync_document_amount(self.object)
        except Exception as e:
            logger.exception('Failed to save invoice: %s', e)
            messages.error(self.request, f'Erreur lors de la création: {e}')
            return self.render_to_response(self.get_context_data(form=form, formset=formset))

        invoice_number = self.object.invoice_number
        messages.success(self.request, f'Facture {invoice_number} créée avec succès.')
        return redirect(self.get_success_url())


class InvoiceUpdateView(FinanceAccessMixin, DashboardAccessMixin, UpdateView):
    model = Invoice
    form_class = FinanceInvoiceForm
    template_name = 'dashboard/finance/invoice_form.html'
    success_url = reverse_lazy('dashboard:invoice_list')

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        if 'formset' not in context:
            context['formset'] = InvoiceLineItemFormSet(
                self.request.POST or None,
                instance=self.object,
                prefix='lines',
            )
        context['page_title'] = f"Modifier {self.object.invoice_number}"
        return context
    
    def form_valid(self, form):
        context = self.get_context_data(form=form)
        formset = context['formset']
        if not formset.is_valid():
            return self.render_to_response(self.get_context_data(form=form, formset=formset))

        form.instance.client = _create_or_select_client(form.cleaned_data, self.request.user)
        form.instance.project = form.cleaned_data.get('project')

        with transaction.atomic():
            self.object = form.save()
            formset.instance = self.object
            formset.save()
            _sync_document_amount(self.object)

        messages.success(self.request, f'Facture {self.object.invoice_number} mise à jour avec succès.')
        return redirect(self.get_success_url())


class InvoiceDeleteView(FinanceAccessMixin, DashboardAccessMixin, DeleteView):
    model = Invoice
    template_name = 'dashboard/finance/invoice_confirm_delete.html'
    success_url = reverse_lazy('dashboard:invoice_list')
    
    def delete(self, request, *args, **kwargs):
        invoice_number = self.get_object().invoice_number
        messages.success(request, f'Facture {invoice_number} supprimée avec succès.')
        return super().delete(request, *args, **kwargs)


class InvoiceStatusUpdateView(FinanceAccessMixin, DashboardAccessMixin, View):
    """Update du statut d'une facture"""
    def post(self, request, pk, new_status):
        invoice = get_object_or_404(Invoice, pk=pk)
        from core.status import InvoiceStatus
        
        if new_status in [status[0] for status in InvoiceStatus.choices]:
            invoice.status = new_status
            invoice.save()
            messages.success(request, f'Statut de la facture {invoice.invoice_number} changé en {invoice.get_status_display()}.')
        else:
            messages.error(request, 'Statut invalide.')
        
        return redirect('dashboard:invoice_detail', pk=invoice.pk)


class InvoicePDFView(FinanceAccessMixin, DashboardAccessMixin, View):
    """Génération PDF professionnelle de facture - Version web"""
    def get(self, request, pk):
        invoice = get_object_or_404(Invoice, pk=pk)
        from core.pdf_utils import WebPDFGenerator
        return WebPDFGenerator.render_from_template(
            'finance/invoice_pdf.html',
            {'document': invoice},
            filename=f"facture-{invoice.invoice_number}.pdf",
            request=request
        )


class ProformaListView(FinanceAccessMixin, DashboardAccessMixin, ListView):
    model = Proforma
    template_name = 'dashboard/finance/proforma_list.html'
    context_object_name = 'proformas'
    paginate_by = 20

    def get_queryset(self):
        queryset = Proforma.objects.select_related('client', 'project', 'created_by', 'converted_to_invoice').prefetch_related('line_items')

        status = self.request.GET.get('status')
        if status:
            queryset = queryset.filter(status=status)

        expiry = self.request.GET.get('expiry')
        today = timezone.now().date()
        if expiry == 'active':
            queryset = queryset.filter(expiry_date__gte=today)
        elif expiry == 'expired':
            queryset = queryset.filter(expiry_date__lt=today)

        search = self.request.GET.get('search')
        if search:
            queryset = queryset.filter(
                Q(proforma_number__icontains=search) |
                Q(client__name__icontains=search)
            )

        return queryset.order_by('-issue_date', '-created_at')
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['page_title'] = 'Proformas'
        proformas = Proforma.objects.all()
        today = timezone.now().date()
        context['stats'] = {
            'total': proformas.count(),
            'sent': proformas.filter(status=InvoiceStatus.SENT).count(),
            'active': proformas.filter(expiry_date__gte=today, status__in=[InvoiceStatus.DRAFT, InvoiceStatus.SENT]).count(),
            'expired': proformas.filter(expiry_date__lt=today, converted_to_invoice__isnull=True).count(),
        }
        return context


class ProformaDetailView(FinanceAccessMixin, DashboardAccessMixin, DetailView):
    model = Proforma
    template_name = 'dashboard/finance/proforma_view.html'
    context_object_name = 'proforma'
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['page_title'] = f"Proforma {self.object.proforma_number}"
        context['line_items'] = self.object.line_items.all().order_by('order', 'created_at')
        context['allowed_statuses'] = get_allowed_transitions(InvoiceStatus, self.object.status)
        
        # Calculer les jours restants jusqu'à expiration
        if not self.object.is_expired:
            days_remaining = (self.object.expiry_date - timezone.now().date()).days
            context['days_remaining'] = max(0, days_remaining)
        
        return context


class ProformaCreateView(FinanceAccessMixin, DashboardAccessMixin, CreateView):
    model = Proforma
    form_class = FinanceProformaForm
    template_name = 'dashboard/finance/proforma_form.html'
    success_url = reverse_lazy('dashboard:proforma_list')

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        if 'formset' not in context:
            context['formset'] = ProformaLineItemFormSet(
                self.request.POST or None,
                instance=self.object,
                prefix='lines',
            )
        context['page_title'] = 'Nouveau Proforma'
        return context
    
    def form_valid(self, form):
        import logging
        logger = logging.getLogger(__name__)

        context = self.get_context_data(form=form)
        formset = context['formset']
        if not formset.is_valid():
            logger.warning('Proforma formset invalid: %s / %s', formset.errors, formset.non_form_errors())
            return self.render_to_response(self.get_context_data(form=form, formset=formset))

        form.instance.client = _create_or_select_client(form.cleaned_data, self.request.user)
        form.instance.project = form.cleaned_data.get('project')
        form.instance.created_by = self.request.user

        try:
            with transaction.atomic():
                self.object = form.save()
                logger.debug('Proforma saved: pk=%s number=%s', self.object.pk, self.object.proforma_number)
                formset.instance = self.object
                saved = formset.save()
                logger.debug('Proforma line items saved: %s', saved)
                _sync_document_amount(self.object)
        except Exception as e:
            logger.exception('Failed to save proforma: %s', e)
            messages.error(self.request, f'Erreur lors de la création: {e}')
            return self.render_to_response(self.get_context_data(form=form, formset=formset))

        proforma_number = self.object.proforma_number
        messages.success(self.request, f'Proforma {proforma_number} créé avec succès.')
        return redirect(self.get_success_url())


class ProformaUpdateView(FinanceAccessMixin, DashboardAccessMixin, UpdateView):
    model = Proforma
    form_class = FinanceProformaForm
    template_name = 'dashboard/finance/proforma_form.html'
    success_url = reverse_lazy('dashboard:proforma_list')

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        if 'formset' not in context:
            context['formset'] = ProformaLineItemFormSet(
                self.request.POST or None,
                instance=self.object,
                prefix='lines',
            )
        context['page_title'] = f"Modifier {self.object.proforma_number}"
        return context
    
    def form_valid(self, form):
        context = self.get_context_data(form=form)
        formset = context['formset']
        if not formset.is_valid():
            return self.render_to_response(self.get_context_data(form=form, formset=formset))

        form.instance.client = _create_or_select_client(form.cleaned_data, self.request.user)
        form.instance.project = form.cleaned_data.get('project')

        with transaction.atomic():
            self.object = form.save()
            formset.instance = self.object
            formset.save()
            _sync_document_amount(self.object)

        messages.success(self.request, 'Proforma mis à jour avec succès.')
        return redirect(self.get_success_url())


class ProformaDeleteView(FinanceAccessMixin, DashboardAccessMixin, DeleteView):
    model = Proforma
    template_name = 'dashboard/finance/proforma_confirm_delete.html'
    success_url = reverse_lazy('dashboard:proforma_list')
    
    def delete(self, request, *args, **kwargs):
        messages.success(request, 'Proforma supprimé avec succès.')
        return super().delete(request, *args, **kwargs)


class ProformaStatusUpdateView(FinanceAccessMixin, DashboardAccessMixin, View):
    """Update du statut d'un proforma"""
    def post(self, request, pk, new_status):
        proforma = get_object_or_404(Proforma, pk=pk)
        from core.status import InvoiceStatus
        
        if new_status in [status[0] for status in InvoiceStatus.choices]:
            proforma.status = new_status
            proforma.save()
            messages.success(request, f'Statut du proforma {proforma.proforma_number} changé en {proforma.get_status_display()}.')
        else:
            messages.error(request, 'Statut invalide.')
        
        return redirect('dashboard:proforma_detail', pk=proforma.pk)


class ProformaPDFView(FinanceAccessMixin, DashboardAccessMixin, View):
    """Génération PDF professionnelle de proforma - Version web"""
    def get(self, request, pk):
        proforma = get_object_or_404(Proforma, pk=pk)
        from core.pdf_utils import WebPDFGenerator
        return WebPDFGenerator.render_from_template(
            'finance/proforma_pdf.html',
            {'document': proforma},
            filename=f"proforma-{proforma.proforma_number}.pdf",
            request=request
        )


class ProformaSendView(FinanceAccessMixin, DashboardAccessMixin, View):
    """Send proforma by email to client"""
    def post(self, request, pk):
        proforma = get_object_or_404(Proforma, pk=pk)
        
        try:
            from core.notifications import send_email_with_template
            from django.utils import timezone
            
            # Prepare email context
            context = {
                'proforma': proforma,
                'client': proforma.client,
                'company': {
                    'name': 'Code Growth Alive',
                    'address': 'Bukavu, République Démocratique du Congo',
                    'email': 'info@codegrowthalive.com',
                    'phone': '+243 XXX XXX XXX',
                }
            }
            
            # Send email
            sent = send_email_with_template(
                subject=f'Proforma {proforma.proforma_number} - {proforma.client.name}',
                recipient_list=[proforma.client.email],
                template_name='proforma_email.html',
                context=context,
                from_email='info@codegrowthalive.com'
            )
            
            # Update sent_date if email was sent successfully
            if sent > 0:
                proforma.sent_date = timezone.now()
                proforma.save(update_fields=['sent_date', 'updated_at'])
                Notification.objects.create(
                    user=request.user,
                    title='Proforma envoyé',
                    message=f'Proforma {proforma.proforma_number} envoyé à {proforma.client.email}',
                    notification_type='general',
                    link=reverse_lazy('dashboard:proforma_detail', kwargs={'pk': proforma.pk}),
                )
                messages.success(
                    request, 
                    f'Proforma {proforma.proforma_number} envoyé à {proforma.client.email}'
                )
            else:
                messages.warning(
                    request, 
                    f'Le proforma n\'a pas pu être envoyé. Vérifiez la configuration email.'
                )
        
        except Exception as e:
            messages.error(request, f'Erreur lors de l\'envoi: {str(e)}')
        
        return redirect('dashboard:proforma_detail', pk=proforma.pk)


class InvoiceSendView(FinanceAccessMixin, DashboardAccessMixin, View):
    """Send invoice by email to client"""
    def post(self, request, pk):
        invoice = get_object_or_404(Invoice, pk=pk)

        try:
            from core.notifications import send_email_with_template

            context = {
                'invoice': invoice,
                'client': invoice.client,
                'company': {
                    'name': 'Code Growth Alive',
                    'address': 'Bukavu, République Démocratique du Congo',
                    'email': 'info@codegrowthalive.com',
                    'phone': '+243 XXX XXX XXX',
                }
            }

            sent = send_email_with_template(
                subject=f'Facture {invoice.invoice_number} - {invoice.client.name}',
                recipient_list=[invoice.client.email],
                template_name='invoice_email.html',
                context=context,
                from_email='info@codegrowthalive.com'
            )

            if sent > 0:
                invoice.sent_date = timezone.now()
                invoice.save(update_fields=['sent_date', 'updated_at'])
                Notification.objects.create(
                    user=request.user,
                    title='Facture envoyée',
                    message=f'Facture {invoice.invoice_number} envoyée à {invoice.client.email}',
                    notification_type='general',
                    link=reverse_lazy('dashboard:invoice_detail', kwargs={'pk': invoice.pk}),
                )
                messages.success(
                    request,
                    f'Facture {invoice.invoice_number} envoyée à {invoice.client.email}'
                )
            else:
                messages.warning(
                    request,
                    f'La facture n\'a pas pu être envoyée. Vérifiez la configuration email.'
                )

        except Exception as e:
            messages.error(request, f'Erreur lors de l\'envoi: {str(e)}')

        return redirect('dashboard:invoice_detail', pk=invoice.pk)


class ProformaConvertToInvoiceView(FinanceAccessMixin, DashboardAccessMixin, View):
    """Convert proforma to invoice"""
    def post(self, request, pk):
        proforma = get_object_or_404(Proforma, pk=pk)
        
        try:
            # Check if already converted
            if proforma.converted_to_invoice:
                messages.info(
                    request,
                    f'Ce proforma a déjà été converti en facture: {proforma.converted_to_invoice.invoice_number}'
                )
            else:
                # Convert proforma to invoice
                invoice = proforma.convert_to_invoice(user=request.user)
                messages.success(
                    request,
                    f'Proforma {proforma.proforma_number} converti en facture {invoice.invoice_number}'
                )
        except Exception as e:
            messages.error(request, f'❌ Erreur lors de la conversion: {str(e)}')
        
        return redirect('dashboard:proforma_detail', pk=proforma.pk)


class PaymentListView(FinanceAccessMixin, DashboardAccessMixin, FilterMixin, ListView):
    model = Payment
    template_name = 'dashboard/finance/payment_list.html'
    context_object_name = 'payments'
    paginate_by = 20
    search_fields = ['client__name', 'reference', 'invoice__invoice_number']

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['page_title'] = 'Paiements'
        context['payment_methods'] = Payment._meta.get_field('payment_method').choices
        return context


class PaymentCreateView(FinanceAccessMixin, DashboardAccessMixin, CreateView):
    model = Payment
    form_class = PaymentForm
    template_name = 'dashboard/finance/payment_form.html'
    success_url = reverse_lazy('dashboard:payment_list')
    
    def form_valid(self, form):
        form.instance.recorded_by = self.request.user
        messages.success(self.request, 'Paiement enregistré avec succès.')
        return super().form_valid(form)
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['page_title'] = 'Nouveau Paiement'
        return context


class PaymentUpdateView(FinanceAccessMixin, DashboardAccessMixin, UpdateView):
    model = Payment
    form_class = PaymentForm
    template_name = 'dashboard/finance/payment_form.html'
    success_url = reverse_lazy('dashboard:payment_list')

    def form_valid(self, form):
        messages.success(self.request, 'Paiement modifié avec succès.')
        return super().form_valid(form)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['page_title'] = 'Modifier le Paiement'
        return context


class PaymentDeleteView(FinanceAccessMixin, DashboardAccessMixin, DeleteView):
    model = Payment
    success_url = reverse_lazy('dashboard:payment_list')

    def delete(self, request, *args, **kwargs):
        messages.success(request, 'Paiement supprimé avec succès.')
        return super().delete(request, *args, **kwargs)


class ExpenseListView(FinanceAccessMixin, DashboardAccessMixin, FilterMixin, ListView):
    model = Expense
    template_name = 'dashboard/finance/expense_list.html'
    context_object_name = 'expenses'
    paginate_by = 20
    search_fields = ['description', 'category']

    def get_queryset(self):
        qs = super().get_queryset()
        category = self.request.GET.get('category')
        if category:
            qs = qs.filter(category=category)
        total = qs.aggregate(total=Sum('amount'))['total'] or 0
        self._total_expenses = total
        return qs

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['page_title'] = 'Dépenses'
        context['total_expenses'] = getattr(self, '_total_expenses', 0)
        context['categories'] = Expense._meta.get_field('category').choices
        return context


class ExpenseCreateView(FinanceAccessMixin, DashboardAccessMixin, CreateView):
    model = Expense
    form_class = ExpenseForm
    template_name = 'dashboard/finance/expense_form.html'
    success_url = reverse_lazy('dashboard:expense_list')
    
    def form_valid(self, form):
        form.instance.recorded_by = self.request.user
        messages.success(self.request, 'Dépense enregistrée avec succès.')
        return super().form_valid(form)
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['page_title'] = 'Nouvelle Dépense'
        return context


class ExpenseUpdateView(FinanceAccessMixin, DashboardAccessMixin, UpdateView):
    model = Expense
    form_class = ExpenseForm
    template_name = 'dashboard/finance/expense_form.html'
    success_url = reverse_lazy('dashboard:expense_list')

    def form_valid(self, form):
        messages.success(self.request, 'Dépense modifiée avec succès.')
        return super().form_valid(form)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['page_title'] = 'Modifier la Dépense'
        return context


class ExpenseDeleteView(FinanceAccessMixin, DashboardAccessMixin, DeleteView):
    model = Expense
    success_url = reverse_lazy('dashboard:expense_list')

    def delete(self, request, *args, **kwargs):
        messages.success(request, 'Dépense supprimée avec succès.')
        return super().delete(request, *args, **kwargs)


class FinancialReportListView(FinanceAccessMixin, DashboardAccessMixin, ListView):
    model = FinancialReport
    template_name = 'dashboard/finance/report_list.html'
    context_object_name = 'reports'
    paginate_by = 12
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['page_title'] = 'Rapports Financiers'
        return context


class GenerateReportView(FinanceAccessMixin, DashboardAccessMixin, View):
    """Génération de rapport financier mensuel"""
    def post(self, request):
        month_start = timezone.now().date().replace(day=1)
        total_revenue = Payment.objects.filter(
            payment_date__year=month_start.year,
            payment_date__month=month_start.month,
        ).aggregate(total=Sum('amount'))['total'] or 0
        total_expenses = Expense.objects.filter(
            expense_date__year=month_start.year,
            expense_date__month=month_start.month,
        ).aggregate(total=Sum('amount'))['total'] or 0
        ohada_summary = {
            'revenue_accounts': {},
            'expense_accounts': {},
        }
        for invoice in Invoice.objects.filter(
            status=InvoiceStatus.PAID,
            issue_date__year=month_start.year,
            issue_date__month=month_start.month,
        ).prefetch_related('line_items'):
            ohada_summary['revenue_accounts'].setdefault(invoice.revenue_account_code, 0)
            ohada_summary['revenue_accounts'][invoice.revenue_account_code] += float(invoice.subtotal)

        for expense in Expense.objects.filter(
            expense_date__year=month_start.year,
            expense_date__month=month_start.month,
        ):
            ohada_summary['expense_accounts'].setdefault(expense.ohada_account_code, 0)
            ohada_summary['expense_accounts'][expense.ohada_account_code] += float(expense.amount)

        report, created = FinancialReport.objects.update_or_create(
            month=month_start,
            defaults={
                'total_revenue': total_revenue,
                'total_expenses': total_expenses,
                'net_profit': total_revenue - total_expenses,
                'accounting_standard': ACCOUNTING_STANDARD,
                'ohada_summary': ohada_summary,
                'generated_by': request.user,
            }
        )
        if created:
            messages.success(request, f'Rapport financier de {month_start:%m/%Y} généré avec succès.')
        else:
            messages.success(request, f'Rapport financier de {month_start:%m/%Y} mis à jour.')
        return redirect('dashboard:report_list')


class TeamReportHistoryListView(ContentAccessMixin, DashboardAccessMixin, ListView):
    model = TeamReportHistory
    template_name = 'dashboard/reports/team_report_list.html'
    context_object_name = 'reports'
    paginate_by = 12

    def get_queryset(self):
        kind = self.request.GET.get('kind', 'weekly')
        queryset = TeamReportHistory.objects.all().order_by('-created_at')
        if kind in {'daily', 'weekly'}:
            queryset = queryset.filter(report_type=kind)
        return queryset

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        kind = self.request.GET.get('kind', 'weekly')
        preview_kind = self.request.GET.get('preview')
        context['page_title'] = 'Historique des rapports équipe'
        context['active_kind'] = kind
        context['daily_count'] = TeamReportHistory.objects.filter(report_type='daily').count()
        context['weekly_count'] = TeamReportHistory.objects.filter(report_type='weekly').count()
        context['pending_reviews'] = TeamReportHistory.objects.filter(report_type='weekly', reviewed_at__isnull=True).count()
        context['email_ready'] = email_delivery_is_configured()
        context['core_team_count'] = get_core_team_recipients().count()
        if preview_kind in {'daily', 'weekly'}:
            context['preview_kind'] = preview_kind
            context['preview_report'] = collect_team_report_data(report_type=preview_kind)
        return context


class SendTeamReportView(ContentAccessMixin, DashboardAccessMixin, View):
    def post(self, request):
        report_type = request.POST.get('report_type', 'weekly')
        if report_type not in {'daily', 'weekly'}:
            messages.error(request, 'Type de rapport invalide.')
            return redirect('dashboard:team_report_list')

        if not email_delivery_is_configured():
            messages.error(
                request,
                "Le SMTP n'est pas configuré. Utilisez la prévisualisation ou complétez les paramètres email avant l'envoi.",
            )
            return redirect(f"{reverse_lazy('dashboard:team_report_list')}?preview={report_type}")

        history, sent_count = send_team_report(report_type=report_type)
        messages.success(
            request,
            f"Rapport {history.get_report_type_display().lower()} envoyé à {sent_count} destinataire(s).",
        )
        return redirect('dashboard:team_report_detail', pk=history.pk)


class TeamReportHistoryDetailView(ContentAccessMixin, DashboardAccessMixin, DetailView):
    model = TeamReportHistory
    template_name = 'dashboard/reports/team_report_detail.html'
    context_object_name = 'report'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['page_title'] = self.object.title
        context['recipient_payloads'] = self.object.payload.get('recipients', [])
        context['report_sections'] = self.object.payload.get('sections', [])
        context['report_label'] = self.object.payload.get('report_type', self.object.report_type)
        return context


class MarkTeamReportReviewedView(ContentAccessMixin, DashboardAccessMixin, View):
    def post(self, request, pk):
        report = get_object_or_404(TeamReportHistory, pk=pk)
        report.reviewed_at = timezone.now()
        report.reviewed_by = request.user
        report.save(update_fields=['reviewed_at', 'reviewed_by', 'updated_at'])
        messages.success(request, 'Rapport marqué comme relu.')
        return redirect('dashboard:team_report_detail', pk=pk)


# ========== SERVICES ==========

class ServiceListView(ServiceAccessMixin, DashboardAccessMixin, FilterMixin, ListView):
    model = Service
    template_name = 'dashboard/services/list.html'
    context_object_name = 'services'
    paginate_by = 20
    search_fields = ['name', 'description']

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['page_title'] = 'Services'
        return context


class ServiceCreateView(ServiceAccessMixin, DashboardAccessMixin, CreateView):
    model = Service
    form_class = ServiceForm
    template_name = 'dashboard/services/form.html'
    success_url = reverse_lazy('dashboard:service_list')
    
    def form_valid(self, form):
        messages.success(self.request, 'Service créé avec succès.')
        return super().form_valid(form)
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['page_title'] = 'Nouveau Service'
        return context


class ServiceUpdateView(ServiceAccessMixin, DashboardAccessMixin, UpdateView):
    model = Service
    form_class = ServiceForm
    template_name = 'dashboard/services/form.html'
    success_url = reverse_lazy('dashboard:service_list')
    
    def form_valid(self, form):
        messages.success(self.request, 'Service modifié avec succès.')
        return super().form_valid(form)
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['page_title'] = 'Modifier Service'
        return context


class ServiceDetailView(ServiceAccessMixin, DashboardAccessMixin, DetailView):
    model = Service
    template_name = 'dashboard/services/detail.html'
    context_object_name = 'service'
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['page_title'] = 'Détails du Service'
        # Récupérer les projets liés à ce service
        context['related_projects'] = Project.objects.filter(
            service=self.object
        ).order_by('-created_at')[:5]
        # Compter les projets utilisant ce service
        context['projects_count'] = Project.objects.filter(service=self.object).count()
        # Images du carrousel
        context['carousel_images'] = self.object.carousel_images.all()
        return context


class ServiceDeleteView(ServiceAccessMixin, DashboardAccessMixin, DeleteView):
    model = Service
    template_name = 'dashboard/services/confirm_delete.html'
    success_url = reverse_lazy('dashboard:service_list')
    
    def delete(self, request, *args, **kwargs):
        messages.success(self.request, 'Service supprimé avec succès.')
        return super().delete(request, *args, **kwargs)
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['page_title'] = 'Supprimer Service'
        # Vérifier si le service est utilisé dans des projets
        context['projects_count'] = Project.objects.filter(service=self.object).count()
        return context


# ========== CAROUSEL SERVICES ==========

class ServiceCarouselCreateView(ServiceAccessMixin, DashboardAccessMixin, CreateView):
    model = ServiceCarousel
    form_class = ServiceCarouselForm
    template_name = 'dashboard/services/carousel_form.html'

    def get_service(self):
        return get_object_or_404(Service, pk=self.kwargs['service_pk'])

    def form_valid(self, form):
        service = self.get_service()
        form.instance.service = service
        messages.success(self.request, 'Image de carrousel ajoutée avec succès.')
        return super().form_valid(form)

    def get_success_url(self):
        return reverse_lazy('dashboard:service_detail', kwargs={'pk': self.kwargs['service_pk']})

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['service'] = self.get_service()
        context['page_title'] = 'Ajouter une image au carrousel'
        return context


class ServiceCarouselUpdateView(ServiceAccessMixin, DashboardAccessMixin, UpdateView):
    model = ServiceCarousel
    form_class = ServiceCarouselForm
    template_name = 'dashboard/services/carousel_form.html'

    def get_service(self):
        return get_object_or_404(Service, pk=self.kwargs['service_pk'])

    def form_valid(self, form):
        messages.success(self.request, 'Image de carrousel modifiée avec succès.')
        return super().form_valid(form)

    def get_success_url(self):
        return reverse_lazy('dashboard:service_detail', kwargs={'pk': self.kwargs['service_pk']})

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['service'] = self.get_service()
        context['page_title'] = 'Modifier l\'image du carrousel'
        return context


class ServiceCarouselDeleteView(ServiceAccessMixin, DashboardAccessMixin, DeleteView):
    model = ServiceCarousel
    template_name = 'dashboard/services/carousel_confirm_delete.html'

    def get_service(self):
        return get_object_or_404(Service, pk=self.kwargs['service_pk'])

    def delete(self, request, *args, **kwargs):
        messages.success(self.request, 'Image de carrousel supprimée avec succès.')
        return super().delete(request, *args, **kwargs)

    def get_success_url(self):
        return reverse_lazy('dashboard:service_detail', kwargs={'pk': self.kwargs['service_pk']})

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['service'] = self.get_service()
        context['page_title'] = 'Supprimer l\'image du carrousel'
        return context



# ========== CONTACTS & QUOTES =========="

class ContactListView(CRMAccessMixin, DashboardAccessMixin, ListView):
    model = Contact
    template_name = 'dashboard/contacts/list.html'
    context_object_name = 'contacts'
    paginate_by = 50
    
    def get_queryset(self):
        queryset = Contact.objects.all().order_by('-created_at')
        
        # Filter by status
        status = self.request.GET.get('status')
        if status:
            queryset = queryset.filter(status=status)
        
        # Filter by priority
        priority = self.request.GET.get('priority')
        if priority:
            queryset = queryset.filter(priority=priority)
            
        # Search
        search = self.request.GET.get('search')
        if search:
            queryset = queryset.filter(
                Q(name__icontains=search) | 
                Q(email__icontains=search) | 
                Q(subject__icontains=search)
            )
        
        return queryset
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['page_title'] = 'Messages'
        context['total_contacts'] = Contact.objects.count()
        context['new_contacts'] = Contact.objects.filter(status='new').count()
        context['in_progress_contacts'] = Contact.objects.filter(status='in_progress').count()
        return context


class ContactDetailView(CRMAccessMixin, DashboardAccessMixin, DetailView):
    model = Contact
    template_name = 'dashboard/contacts/detail.html'
    context_object_name = 'contact'
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['page_title'] = 'Message de' + f' {self.object.name}'
        # Get all staff users for assignment dropdown
        from django.contrib.auth import get_user_model
        User = get_user_model()
        context['staff_users'] = User.objects.filter(is_staff=True)
        return context
    
    def post(self, request, pk):
        """Handle status updates and notes"""
        contact = self.get_object()
        
        if 'status' in request.POST:
            contact.status = request.POST.get('status')
            contact.save()
            messages.success(request, 'Statut mis à jour.')
        
        if 'priority' in request.POST:
            contact.priority = request.POST.get('priority')
            contact.save()
            messages.success(request, 'Priorité mise à jour.')
        
        if 'notes' in request.POST:
            contact.notes = request.POST.get('notes')
            contact.save()
            messages.success(request, 'Notes enregistrées.')
        
        if 'assigned_to' in request.POST:
            from django.contrib.auth import get_user_model
            User = get_user_model()
            user_id = request.POST.get('assigned_to')
            if user_id:
                contact.assigned_to = User.objects.get(pk=user_id)
            else:
                contact.assigned_to = None
            contact.save()
            messages.success(request, 'Attribution mise à jour.')
        
        return redirect('dashboard:contact_detail', pk=pk)


class ContactDeleteView(CRMAccessMixin, DashboardAccessMixin, DeleteView):
    model = Contact
    success_url = reverse_lazy('dashboard:contact_list')

    def delete(self, request, *args, **kwargs):
        messages.success(request, 'Message supprimé avec succès.')
        return super().delete(request, *args, **kwargs)


class QuoteListView(CRMAccessMixin, DashboardAccessMixin, ListView):
    model = Quote
    template_name = 'dashboard/quotes/list.html'
    context_object_name = 'quotes'
    paginate_by = 50
    
    def get_queryset(self):
        queryset = Quote.objects.all().order_by('-created_at')
        
        # Filter by status
        status = self.request.GET.get('status')
        if status:
            queryset = queryset.filter(status=status)
        
        # Filter by service
        service = self.request.GET.get('service')
        if service:
            queryset = queryset.filter(service_id=service)
            
        # Search
        search = self.request.GET.get('search')
        if search:
            queryset = queryset.filter(
                Q(company_name__icontains=search) | 
                Q(contact_name__icontains=search) | 
                Q(project_title__icontains=search)
            )
        
        return queryset
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['page_title'] = 'Demandes de Devis'
        context['total_quotes'] = Quote.objects.count()
        context['pending_quotes'] = Quote.objects.filter(status='pending').count()
        context['sent_quotes'] = Quote.objects.filter(status='sent').count()
        context['services'] = Service.objects.all()
        return context


class NewsletterSubscriberListView(ContentAccessMixin, DashboardAccessMixin, ListView):
    model = NewsletterSubscription
    template_name = 'dashboard/newsletter/list.html'
    context_object_name = 'subscribers'
    paginate_by = 50

    def get_queryset(self):
        queryset = NewsletterSubscription.objects.all().order_by('-subscribed_at')
        status = self.request.GET.get('status')
        search = self.request.GET.get('search')

        if status == 'active':
            queryset = queryset.filter(status='active')
        elif status == 'pending':
            queryset = queryset.filter(status='pending')
        elif status == 'unsubscribed':
            queryset = queryset.filter(status='unsubscribed')

        if search:
            queryset = queryset.filter(
                Q(email__icontains=search) |
                Q(name__icontains=search) |
                Q(phone__icontains=search)
            )

        return queryset

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['page_title'] = 'Newsletter'
        context['total_subscribers'] = NewsletterSubscription.objects.count()
        context['active_subscribers'] = NewsletterSubscription.objects.filter(status='active').count()
        return context


class NewsletterExportSubscribersView(ContentAccessMixin, DashboardAccessMixin, View):
    """Export CSV des abonnés"""

    def get(self, request):
        import csv
        from django.http import HttpResponse

        response = HttpResponse(content_type='text/csv; charset=utf-8')
        response['Content-Disposition'] = 'attachment; filename="newsletter_subscribers.csv"'
        response.write('\ufeff')  # BOM for Excel

        writer = csv.writer(response)
        writer.writerow(['Email', 'Nom', 'Téléphone', 'Statut', 'Source', 'Abonné le', 'Confirmé le'])

        qs = NewsletterSubscription.objects.all().order_by('-subscribed_at')
        for sub in qs:
            writer.writerow([
                sub.email,
                sub.name,
                sub.phone,
                sub.get_status_display(),
                sub.get_source_display(),
                sub.subscribed_at.strftime('%d/%m/%Y %H:%M') if sub.subscribed_at else '',
                sub.confirmed_at.strftime('%d/%m/%Y %H:%M') if sub.confirmed_at else '',
            ])

        return response


class NewsletterSubscriberDeleteView(ContentAccessMixin, DashboardAccessMixin, DeleteView):
    model = NewsletterSubscription
    success_url = reverse_lazy('dashboard:newsletter_subscribers')

    def delete(self, request, *args, **kwargs):
        messages.success(request, 'Abonné supprimé avec succès.')
        return super().delete(request, *args, **kwargs)


# ==================== NEWSLETTER MANAGEMENT ====================

class NewsletterListView(ContentAccessMixin, DashboardAccessMixin, ListView):
    """Liste de toutes les newsletters"""
    model = Newsletter
    template_name = 'dashboard/newsletter/newsletter_list.html'
    context_object_name = 'newsletters'
    paginate_by = 25
    
    def get_queryset(self):
        queryset = Newsletter.objects.all().order_by('-created_at')
        status = self.request.GET.get('status')
        if status:
            queryset = queryset.filter(status=status)
        return queryset
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['page_title'] = 'Newsletters'
        context['total_newsletters'] = Newsletter.objects.count()
        context['sent_newsletters'] = Newsletter.objects.filter(status='sent').count()
        context['draft_newsletters'] = Newsletter.objects.filter(status='draft').count()
        context['scheduled_newsletters'] = Newsletter.objects.filter(status='scheduled').count()
        context['active_subscribers'] = NewsletterSubscription.objects.filter(status='active').count()
        context['uses_console_email_backend'] = not email_delivery_is_configured()
        return context


class NewsletterCreateView(ContentAccessMixin, DashboardAccessMixin, CreateView):
    """Créer une nouvelle newsletter"""
    model = Newsletter
    form_class = NewsletterForm
    template_name = 'dashboard/newsletter/newsletter_form.html'
    
    def form_valid(self, form):
        self.object = form.save(commit=False)
        self.object.created_by = self.request.user
        self.object.recipient_count = NewsletterSubscription.objects.filter(status='active').count()
        self.object.status = 'scheduled' if self.object.scheduled_at else 'draft'
        self.object.save()
        messages.success(self.request, 'Newsletter créée avec succès!')
        return redirect(self.get_success_url())
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['page_title'] = 'Créer une Newsletter'
        context['active_subscribers'] = NewsletterSubscription.objects.filter(status='active').count()
        context['uses_console_email_backend'] = not email_delivery_is_configured()
        return context
    
    def get_success_url(self):
        return reverse_lazy('dashboard:newsletter_detail', kwargs={'pk': self.object.pk})


class NewsletterEditView(ContentAccessMixin, DashboardAccessMixin, UpdateView):
    """Éditer une newsletter (seulement si brouillon)"""
    model = Newsletter
    form_class = NewsletterForm
    template_name = 'dashboard/newsletter/newsletter_form.html'
    
    def get_queryset(self):
        # Empêcher la modification des newsletters déjà envoyées.
        return Newsletter.objects.filter(status__in=['draft', 'failed', 'scheduled'])
    
    def form_valid(self, form):
        self.object = form.save(commit=False)
        self.object.recipient_count = NewsletterSubscription.objects.filter(status='active').count()
        self.object.status = 'scheduled' if self.object.scheduled_at else 'draft'
        self.object.save()
        messages.success(self.request, 'Newsletter mise à jour!')
        return redirect(self.get_success_url())
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['page_title'] = f'Éditer: {self.object.title}'
        context['active_subscribers'] = NewsletterSubscription.objects.filter(status='active').count()
        context['uses_console_email_backend'] = not email_delivery_is_configured()
        return context
    
    def get_success_url(self):
        return reverse_lazy('dashboard:newsletter_detail', kwargs={'pk': self.object.pk})


class NewsletterDetailView(ContentAccessMixin, DashboardAccessMixin, DetailView):
    """Détails d'une newsletter et ses logs d'envoi"""
    model = Newsletter
    template_name = 'dashboard/newsletter/newsletter_detail.html'
    context_object_name = 'newsletter'
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['page_title'] = self.object.title
        context['logs'] = NewsletterLog.objects.filter(newsletter=self.object).order_by('-sent_at')
        context['success_logs'] = context['logs'].filter(status='success').count()
        context['failed_logs'] = context['logs'].filter(status='failed').count()
        context['uses_console_email_backend'] = not email_delivery_is_configured()
        return context


class NewsletterSendView(ContentAccessMixin, DashboardAccessMixin, View):
    """Action pour envoyer une newsletter"""
    
    def post(self, request, pk):
        from core.notifications import send_newsletter_to_subscribers
        
        newsletter = get_object_or_404(Newsletter, pk=pk)
        
        # Vérifier que c'est un brouillon ou un envoi échoué
        if newsletter.status not in ['draft', 'failed', 'scheduled']:
            messages.error(request, f'❌ Impossible d\'envoyer une newsletter {newsletter.get_status_display()}')
            return redirect('dashboard:newsletter_detail', pk=pk)
        
        # Vérifier qu'il y a des abonnés
        active_subs = NewsletterSubscription.objects.filter(status='active').count()
        if active_subs == 0:
            messages.error(request, '❌ Aucun abonné actif trouvé!')
            return redirect('dashboard:newsletter_detail', pk=pk)
        
        try:
            sent_count = send_newsletter_to_subscribers(newsletter)
            messages.success(
                request,
                f'Newsletter envoyée avec succès!\n'
                f'📧 {sent_count} emails envoyés sur {active_subs} abonnés'
            )
        except Exception as e:
            messages.error(request, f'❌ Erreur lors de l\'envoi: {str(e)}')
        
        return redirect('dashboard:newsletter_detail', pk=pk)


class NewsletterDeleteView(ContentAccessMixin, DashboardAccessMixin, DeleteView):
    """Supprimer une newsletter"""
    model = Newsletter
    template_name = 'dashboard/newsletter/newsletter_confirm_delete.html'
    
    def get_queryset(self):
        # Empêcher la suppression des newsletters déjà envoyées.
        return Newsletter.objects.filter(status__in=['draft', 'failed', 'scheduled'])
    
    def delete(self, request, *args, **kwargs):
        messages.success(request, 'Newsletter supprimée!')
        return super().delete(request, *args, **kwargs)
    
    def get_success_url(self):
        return reverse_lazy('dashboard:newsletter_list')
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['page_title'] = 'Confirmer la suppression'
        return context


class NewsletterLogListView(ContentAccessMixin, DashboardAccessMixin, ListView):
    """Liste des logs d'une newsletter"""
    model = NewsletterLog
    template_name = 'dashboard/newsletter/newsletter_log_list.html'
    context_object_name = 'logs'
    paginate_by = 50
    
    def get_queryset(self):
        newsletter_id = self.kwargs.get('newsletter_id')
        return NewsletterLog.objects.filter(newsletter_id=newsletter_id).order_by('-sent_at')
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        newsletter_id = self.kwargs.get('newsletter_id')
        newsletter = get_object_or_404(Newsletter, pk=newsletter_id)
        context['page_title'] = f'Logs: {newsletter.title}'
        context['newsletter'] = newsletter
        context['success_count'] = context['logs'].filter(status='success').count()
        context['failed_count'] = context['logs'].filter(status='failed').count()
        return context


class QuoteDetailView(CRMAccessMixin, DashboardAccessMixin, DetailView):
    model = Quote
    template_name = 'dashboard/quotes/detail.html'
    context_object_name = 'quote'
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['page_title'] = 'Devis:' + f' {self.object.project_title}'
        # Get all staff users for assignment dropdown
        from django.contrib.auth import get_user_model
        User = get_user_model()
        context['staff_users'] = User.objects.filter(is_staff=True)
        return context
    
    def post(self, request, pk):
        """Handle status updates and estimated price"""
        quote = self.get_object()
        
        if 'status' in request.POST:
            quote.status = request.POST.get('status')
            quote.save()
            messages.success(request, 'Statut mis à jour.')
        
        if 'estimated_price' in request.POST:
            try:
                quote.estimated_price = float(request.POST.get('estimated_price'))
                quote.save()
                messages.success(request, 'Prix estimé enregistré.')
            except ValueError:
                messages.error(request, 'Prix invalide.')
        
        if 'assigned_to' in request.POST:
            from django.contrib.auth import get_user_model
            User = get_user_model()
            user_id = request.POST.get('assigned_to')
            if user_id:
                quote.assigned_to = User.objects.get(pk=user_id)
            else:
                quote.assigned_to = None
            quote.save()
            messages.success(request, 'Attribution mise à jour.')
        
        return redirect('dashboard:quote_detail', pk=pk)


class QuoteDeleteView(CRMAccessMixin, DashboardAccessMixin, DeleteView):
    model = Quote
    success_url = reverse_lazy('dashboard:quote_list')

    def delete(self, request, *args, **kwargs):
        messages.success(request, 'Demande de devis supprimée avec succès.')
        return super().delete(request, *args, **kwargs)


# ========== NOTIFICATIONS ==========

class NotificationListView(DashboardAccessMixin, ListView):
    model = Notification
    template_name = 'dashboard/notifications.html'
    context_object_name = 'notifications'
    paginate_by = 50
    
    def get_queryset(self):
        queryset = Notification.objects.filter(user=self.request.user)
        status = self.request.GET.get('status')
        notification_type = self.request.GET.get('type')
        if status == 'unread':
            queryset = queryset.filter(is_read=False)
        elif status == 'read':
            queryset = queryset.filter(is_read=True)
        if notification_type:
            queryset = queryset.filter(notification_type=notification_type)
        return queryset
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['page_title'] = 'Notifications'
        context['active_status'] = self.request.GET.get('status', 'all')
        context['notification_types'] = Notification.NOTIFICATION_TYPE
        context['unread_count'] = Notification.objects.filter(user=self.request.user, is_read=False).count()
        context['can_create_notifications'] = self.request.user.can_manage_users
        return context


class MarkNotificationReadView(DashboardAccessMixin, View):
    def post(self, request, pk):
        notification = get_object_or_404(Notification, pk=pk, user=request.user)
        notification.is_read = True
        notification.save()
        return redirect('dashboard:notifications')


class MarkAllNotificationsReadView(DashboardAccessMixin, View):
    def post(self, request):
        updated = Notification.objects.filter(user=request.user, is_read=False).update(is_read=True)
        messages.success(request, f'{updated} notification(s) marquée(s) comme lue(s).')
        return redirect('dashboard:notifications')


class NotificationCreateView(UserManagementMixin, DashboardAccessMixin, View):
    template_name = 'dashboard/notifications_form.html'

    def get(self, request):
        return render(request, self.template_name, {
            'form': ManualNotificationForm(),
            'page_title': 'Nouvelle notification interne',
            'email_ready': email_backend_can_send(),
        })

    def post(self, request):
        form = ManualNotificationForm(request.POST)
        if not form.is_valid():
            return render(request, self.template_name, {
                'form': form,
                'page_title': 'Nouvelle notification interne',
                'email_ready': email_backend_can_send(),
            })

        users = User.objects.filter(is_active=True).filter(
            Q(role__in=form.cleaned_data['roles']) | Q(pk__in=form.cleaned_data['users'])
        ).distinct()

        notifications = [
            Notification(
                user=user,
                title=form.cleaned_data['title'],
                message=form.cleaned_data['message'],
                notification_type=form.cleaned_data['notification_type'],
                link=form.cleaned_data['link'],
            )
            for user in users
        ]
        Notification.objects.bulk_create(notifications)

        email_sent = 0
        if form.cleaned_data['send_email']:
            if not email_backend_can_send():
                messages.warning(request, 'Notification créée, mais email non envoyé: aucun backend email utilisable.')
            else:
                recipient_list = [user.email for user in users if user.email]
                if recipient_list:
                    html_message = (
                        '<div style="font-family:Arial,sans-serif;line-height:1.6;color:#0f172a">'
                        f'<h2>{escape(form.cleaned_data["title"])}</h2>'
                        f'{linebreaks(escape(form.cleaned_data["message"]))}'
                        f'<p><a href="{escape(form.cleaned_data["link"] or getattr(settings, "DASHBOARD_URL", "/dashboard/"))}">Ouvrir le dashboard</a></p>'
                        '</div>'
                    )
                    email_sent = send_email_with_template(
                        subject=f'[CGA] {form.cleaned_data["title"]}',
                        recipient_list=recipient_list,
                        html_message=html_message,
                        fail_silently=True,
                    )

        messages.success(
            request,
            f'Notification créée pour {len(notifications)} destinataire(s). Email envoyé: {email_sent}.',
        )
        return redirect('dashboard:notifications')


# ========== SITE SETTINGS ==========

class SiteSettingsView(UserManagementMixin, DashboardAccessMixin, UpdateView):
    """Vue pour gérer les paramètres et statistiques du site"""
    model = SiteSettings
    template_name = 'dashboard/settings/site_settings.html'
    fields = [
        'clients_count', 'projects_completed', 'years_experience', 
        'team_members_count', 'services_count',
        'phone_number', 'email_address', 'address',
        'working_hours',
        'facebook_url', 'twitter_url', 'linkedin_url', 
        'instagram_url', 'youtube_url', 'github_url',
        'newsletter_description',
        'smtp_host', 'smtp_port', 'smtp_username', 'smtp_password',
        'smtp_use_tls', 'smtp_use_ssl', 'smtp_timeout',
        'default_from_email', 'server_email', 'info_email', 'newsletter_email',
        'meta_description', 'meta_keywords'
    ]
    success_url = reverse_lazy('dashboard:site_settings')

    def get_form(self, form_class=None):
        form = super().get_form(form_class)
        form.base_fields['smtp_password'].widget = forms.PasswordInput(
            attrs={'autocomplete': 'new-password', 'placeholder': 'Laisser vide pour conserver'},
            render_value=False,
        )
        return form
    
    def get_object(self, queryset=None):
        """Récupère ou crée l'instance de paramètres"""
        return SiteSettings.get_settings()
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['page_title'] = 'Paramètres du Site'
        return context
    
    def form_valid(self, form):
        # If the password field was left empty, preserve the existing encrypted value
        if not form.cleaned_data.get('smtp_password'):
            form.instance.smtp_password = self.get_object().smtp_password
        form.instance.updated_by = self.request.user
        messages.success(self.request, 'Les paramètres du site ont été mis à jour avec succès.')
        return super().form_valid(form)


# ========== SITE CONTENT MANAGEMENT ==========

class HomePageContentView(ContentAccessMixin, DashboardAccessMixin, UpdateView):
    model = HomePage
    form_class = HomePageForm
    template_name = 'dashboard/content/homepage_form.html'
    success_url = reverse_lazy('dashboard:content_homepage')

    def get_object(self, queryset=None):
        return HomePage.objects.filter(is_active=True).first() or HomePage.objects.create(
            hero_subtitle='Présentez ici la proposition de valeur principale de CGA.',
            about_text='Décrivez brièvement la mission, l’équipe et l’impact de CGA.',
            is_active=True,
        )

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['page_title'] = 'Page d’accueil'
        return context

    def form_valid(self, form):
        messages.success(self.request, 'Le contenu de la page d’accueil a été mis à jour.')
        return super().form_valid(form)


class TestimonialListView(ContentAccessMixin, DashboardAccessMixin, FilterMixin, ListView):
    model = Testimonial
    template_name = 'dashboard/content/testimonial_list.html'
    context_object_name = 'testimonials'
    paginate_by = 20
    search_fields = ['client_name', 'client_company', 'testimonial']

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['page_title'] = 'Témoignages'
        return context


class TestimonialCreateView(ContentAccessMixin, DashboardAccessMixin, CreateView):
    model = Testimonial
    form_class = TestimonialForm
    template_name = 'dashboard/content/testimonial_form.html'
    success_url = reverse_lazy('dashboard:testimonial_list')

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['page_title'] = 'Nouveau Témoignage'
        return context

    def form_valid(self, form):
        messages.success(self.request, 'Témoignage créé avec succès.')
        return super().form_valid(form)


class TestimonialUpdateView(ContentAccessMixin, DashboardAccessMixin, UpdateView):
    model = Testimonial
    form_class = TestimonialForm
    template_name = 'dashboard/content/testimonial_form.html'
    success_url = reverse_lazy('dashboard:testimonial_list')

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['page_title'] = 'Modifier Témoignage'
        return context

    def form_valid(self, form):
        messages.success(self.request, 'Témoignage modifié avec succès.')
        return super().form_valid(form)


class TestimonialDeleteView(ContentAccessMixin, DashboardAccessMixin, DeleteView):
    model = Testimonial
    template_name = 'dashboard/content/testimonial_confirm_delete.html'
    success_url = reverse_lazy('dashboard:testimonial_list')


class CoreTeamMemberListView(ContentAccessMixin, DashboardAccessMixin, ListView):
    model = User
    template_name = 'dashboard/content/team_list.html'
    context_object_name = 'members'
    paginate_by = 20

    def get_queryset(self):
        return User.objects.filter(is_core_team=True).order_by('display_order', 'first_name')

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['page_title'] = 'Équipe'
        return context


class CoreTeamMemberUpdateView(ContentAccessMixin, DashboardAccessMixin, UpdateView):
    model = User
    form_class = CoreTeamMemberForm
    template_name = 'dashboard/content/team_form.html'
    success_url = reverse_lazy('dashboard:team_list')

    def get_queryset(self):
        return User.objects.filter(is_core_team=True)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['page_title'] = 'Modifier Membre'
        return context


class CoreTeamMemberDeleteView(ContentAccessMixin, DashboardAccessMixin, DeleteView):
    model = User
    template_name = 'dashboard/content/team_confirm_delete.html'
    success_url = reverse_lazy('dashboard:team_list')

    def get_queryset(self):
        return User.objects.filter(is_core_team=True)

    def form_valid(self, form):
        self.object.is_core_team = False
        self.object.save()
        messages.success(self.request, 'Membre retiré de l\'équipe principale.')
        return redirect(self.success_url)


class TechnologyListView(ContentAccessMixin, DashboardAccessMixin, FilterMixin, ListView):
    model = Technology
    template_name = 'dashboard/content/technology_list.html'
    context_object_name = 'technologies'
    paginate_by = 30
    search_fields = ['name']

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['page_title'] = 'Technologies'
        context['categories'] = Technology.CATEGORY_CHOICES
        return context


class TechnologyCreateView(ContentAccessMixin, DashboardAccessMixin, CreateView):
    model = Technology
    form_class = TechnologyForm
    template_name = 'dashboard/content/technology_form.html'
    success_url = reverse_lazy('dashboard:technology_list')

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['page_title'] = 'Nouvelle Technologie'
        return context

    def form_valid(self, form):
        messages.success(self.request, 'Technologie créée avec succès.')
        return super().form_valid(form)


class TechnologyUpdateView(ContentAccessMixin, DashboardAccessMixin, UpdateView):
    model = Technology
    form_class = TechnologyForm
    template_name = 'dashboard/content/technology_form.html'
    success_url = reverse_lazy('dashboard:technology_list')

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['page_title'] = 'Modifier Technologie'
        return context


class TechnologyDeleteView(ContentAccessMixin, DashboardAccessMixin, DeleteView):
    model = Technology
    template_name = 'dashboard/content/technology_confirm_delete.html'
    success_url = reverse_lazy('dashboard:technology_list')


class PortfolioProjectListView(ContentAccessMixin, DashboardAccessMixin, FilterMixin, ListView):
    model = PortfolioProject
    template_name = 'dashboard/content/portfolio_list.html'
    context_object_name = 'portfolio_projects'
    paginate_by = 20
    search_fields = ['title', 'description', 'client_name']

    def get_queryset(self):
        qs = super().get_queryset()
        return qs.select_related('service').prefetch_related('technologies', 'team_members')

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['page_title'] = 'Portfolio'
        context['categories'] = PortfolioProject.CATEGORY_CHOICES
        return context


class PortfolioProjectCreateView(ContentAccessMixin, DashboardAccessMixin, CreateView):
    model = PortfolioProject
    form_class = PortfolioProjectForm
    template_name = 'dashboard/content/portfolio_form.html'
    success_url = reverse_lazy('dashboard:portfolio_list')

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['page_title'] = 'Nouveau Projet Portfolio'
        return context

    def form_valid(self, form):
        messages.success(self.request, 'Projet portfolio créé avec succès.')
        return super().form_valid(form)


class PortfolioProjectUpdateView(ContentAccessMixin, DashboardAccessMixin, UpdateView):
    model = PortfolioProject
    form_class = PortfolioProjectForm
    template_name = 'dashboard/content/portfolio_form.html'
    success_url = reverse_lazy('dashboard:portfolio_list')

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['page_title'] = 'Modifier Projet Portfolio'
        return context


class PortfolioProjectDeleteView(ContentAccessMixin, DashboardAccessMixin, DeleteView):
    model = PortfolioProject
    template_name = 'dashboard/content/portfolio_confirm_delete.html'
    success_url = reverse_lazy('dashboard:portfolio_list')


class LegalPageListView(ContentAccessMixin, DashboardAccessMixin, FilterMixin, ListView):
    model = LegalPage
    template_name = 'dashboard/content/legal_list.html'
    context_object_name = 'legal_pages'
    paginate_by = 20
    search_fields = ['title', 'content']

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['page_title'] = 'Pages Légales'
        context['page_types'] = LegalPage.PAGE_TYPE_CHOICES
        return context


class LegalPageCreateView(ContentAccessMixin, DashboardAccessMixin, CreateView):
    model = LegalPage
    form_class = LegalPageForm
    template_name = 'dashboard/content/legal_form.html'
    success_url = reverse_lazy('dashboard:legal_page_list')

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['page_title'] = 'Nouvelle Page Légale'
        return context

    def form_valid(self, form):
        form.instance.updated_by = self.request.user
        messages.success(self.request, 'Page légale créée avec succès.')
        return super().form_valid(form)


class LegalPageUpdateView(ContentAccessMixin, DashboardAccessMixin, UpdateView):
    model = LegalPage
    form_class = LegalPageForm
    template_name = 'dashboard/content/legal_form.html'
    success_url = reverse_lazy('dashboard:legal_page_list')

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['page_title'] = 'Modifier Page Légale'
        return context

    def form_valid(self, form):
        form.instance.updated_by = self.request.user
        messages.success(self.request, 'Page légale modifiée avec succès.')
        return super().form_valid(form)


class LegalPageDeleteView(ContentAccessMixin, DashboardAccessMixin, DeleteView):
    model = LegalPage
    template_name = 'dashboard/content/legal_confirm_delete.html'
    success_url = reverse_lazy('dashboard:legal_page_list')


# ========== PARTNERS ==========

class PartnerListView(ContentAccessMixin, DashboardAccessMixin, ListView):
    model = Partner
    template_name = 'dashboard/partners/list.html'
    context_object_name = 'partners'
    paginate_by = 20
    
    def get_queryset(self):
        queryset = Partner.objects.all()
        search = self.request.GET.get('search')
        if search:
            queryset = queryset.filter(
                Q(name__icontains=search) | 
                Q(description__icontains=search)
            )
        return queryset
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['page_title'] = 'Partenaires'
        return context


class PartnerCreateView(ContentAccessMixin, DashboardAccessMixin, CreateView):
    model = Partner
    form_class = PartnerForm
    template_name = 'dashboard/partners/form.html'
    success_url = reverse_lazy('dashboard:partner_list')
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['page_title'] = 'Nouveau Partenaire'
        return context
    
    def form_valid(self, form):
        messages.success(self.request, 'Partenaire créé avec succès.')
        return super().form_valid(form)


class PartnerUpdateView(ContentAccessMixin, DashboardAccessMixin, UpdateView):
    model = Partner
    form_class = PartnerForm
    template_name = 'dashboard/partners/form.html'
    success_url = reverse_lazy('dashboard:partner_list')
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['page_title'] = 'Modifier Partenaire'
        return context
    
    def form_valid(self, form):
        messages.success(self.request, 'Partenaire modifié avec succès.')
        return super().form_valid(form)


class PartnerDeleteView(ContentAccessMixin, DashboardAccessMixin, DeleteView):
    model = Partner
    template_name = 'dashboard/partners/confirm_delete.html'
    success_url = reverse_lazy('dashboard:partner_list')
    
    def delete(self, request, *args, **kwargs):
        messages.success(request, 'Partenaire supprimé avec succès.')
        return super().delete(request, *args, **kwargs)


# ========== PROFILE MANAGEMENT ==========

class ProfileView(DashboardAccessMixin, UpdateView):
    """Vue pour gérer le profil utilisateur"""
    model = User
    template_name = 'dashboard/profile/edit.html'
    success_url = reverse_lazy('dashboard:profile')
    
    def get_form_class(self):
        from django import forms
        class DashboardProfileForm(forms.ModelForm):
            class Meta:
                model = User
                fields = ['first_name', 'last_name', 'email', 'phone', 'avatar',
                          'position', 'bio', 'portfolio_bio', 'linkedin',
                          'skills', 'display_order', 'is_core_team']
                widgets = {
                    'first_name': forms.TextInput(attrs={'class': 'form-control'}),
                    'last_name': forms.TextInput(attrs={'class': 'form-control'}),
                    'email': forms.EmailInput(attrs={'class': 'form-control'}),
                    'phone': forms.TextInput(attrs={'class': 'form-control', 'placeholder': '+XXX XX XX XX XX'}),
                    'avatar': forms.FileInput(attrs={'class': 'form-control'}),
                    'position': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Votre poste (ex: Développeur Fullstack)'}),
                    'bio': forms.Textarea(attrs={'class': 'form-control', 'rows': 3, 'placeholder': 'Courte biographie publique'}),
                    'portfolio_bio': forms.Textarea(attrs={'class': 'form-control', 'rows': 4, 'placeholder': 'Biographie longue pour la page portfolio'}),
                    'linkedin': forms.URLInput(attrs={'class': 'form-control', 'placeholder': 'https://linkedin.com/in/votreprofil'}),
                    'skills': forms.Textarea(attrs={'class': 'form-control', 'rows': 3, 'placeholder': 'Python, Django, React, PostgreSQL, Docker… (séparées par des virgules)'}),
                    'display_order': forms.NumberInput(attrs={'class': 'form-control'}),
                    'is_core_team': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
                }
        return DashboardProfileForm
    
    def get_object(self, queryset=None):
        return self.request.user
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['page_title'] = 'Mon Profil'
        return context
    
    def form_valid(self, form):
        messages.success(self.request, 'Votre profil a été mis à jour avec succès.')
        return super().form_valid(form)


# ========== USER MANAGEMENT ==========

class UserListView(UserManagementMixin, DashboardAccessMixin, ListView):
    """Liste des utilisateurs"""
    model = User
    template_name = 'dashboard/users/list.html'
    context_object_name = 'users'
    paginate_by = 20
    
    def get_queryset(self):
        queryset = User.objects.all().order_by('-date_joined')
        role = self.request.GET.get('role')
        status = self.request.GET.get('status')

        if role:
            queryset = queryset.filter(role=role)
        
        if status == 'active':
            queryset = queryset.filter(is_active=True)
        elif status == 'inactive':
            queryset = queryset.filter(is_active=False)
        
        return queryset
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['page_title'] = 'Gestion des Utilisateurs'
        context['total_users'] = User.objects.count()
        context['active_users'] = User.objects.filter(is_active=True).count()
        context['staff_users'] = User.objects.filter(is_staff=True).count()
        context['roles'] = User.ROLE_CHOICES
        context['can_delete_users'] = self.request.user.can_manage_users
        return context


class UserDetailView(UserManagementMixin, DashboardAccessMixin, DetailView):
    """Détails d'un utilisateur"""
    model = User
    template_name = 'dashboard/users/detail.html'
    context_object_name = 'user_detail'
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['page_title'] = self.object.get_full_name() or self.object.username
        context['projects_managed'] = Project.objects.filter(project_manager=self.object)
        context['projects_member'] = Project.objects.filter(team_members=self.object)
        context['can_delete_user'] = self.request.user.can_manage_users and self.request.user.pk != self.object.pk
        return context


class UserCreateView(UserManagementMixin, DashboardAccessMixin, CreateView):
    """Création d'un nouvel utilisateur"""
    model = User
    form_class = UserCreateForm
    template_name = 'dashboard/users/form.html'
    success_url = reverse_lazy('dashboard:user_list')
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['page_title'] = 'Nouvel Utilisateur'
        context['action'] = 'create'
        return context
    
    def form_valid(self, form):
        messages.success(self.request, 'Utilisateur créé avec succès.')
        return super().form_valid(form)


class UserUpdateView(UserManagementMixin, DashboardAccessMixin, UpdateView):
    """Modification d'un utilisateur"""
    model = User
    form_class = UserUpdateForm
    template_name = 'dashboard/users/form.html'
    success_url = reverse_lazy('dashboard:user_list')
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['page_title'] = 'Modifier Utilisateur'
        context['action'] = 'update'
        return context
    
    def form_valid(self, form):
        messages.success(self.request, 'Utilisateur modifié avec succès.')
        return super().form_valid(form)


class UserDeleteView(AdminOnlyMixin, DashboardAccessMixin, DeleteView):
    """Suppression d'un utilisateur"""
    model = User
    template_name = 'dashboard/users/confirm_delete.html'
    success_url = reverse_lazy('dashboard:user_list')

    def dispatch(self, request, *args, **kwargs):
        target = self.get_object()
        if request.user.pk == target.pk:
            messages.error(request, "Vous ne pouvez pas supprimer votre propre compte.")
            return redirect('dashboard:user_detail', pk=target.pk)
        return super().dispatch(request, *args, **kwargs)

    def form_valid(self, form):
        messages.success(self.request, 'Utilisateur supprimé avec succès.')
        return super().form_valid(form)


# ========== FEEDBACKS (Avis & Évaluations) ==========

class FeedbackListView(ContentAccessMixin, DashboardAccessMixin, ListView):
    """Liste de tous les feedbacks avec filtrage par statut"""
    model = Feedback
    template_name = 'dashboard/feedbacks/list.html'
    context_object_name = 'feedbacks'
    paginate_by = 20
    
    def get_queryset(self):
        queryset = Feedback.objects.all()
        status = self.request.GET.get('status')
        rating = self.request.GET.get('rating')
        search = self.request.GET.get('search')
        
        if status:
            queryset = queryset.filter(status=status)
        if rating:
            queryset = queryset.filter(rating=rating)
        if search:
            queryset = queryset.filter(Q(name__icontains=search) | Q(subject__icontains=search) | Q(message__icontains=search))
        
        return queryset.order_by('-created_at')
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['page_title'] = 'Gestion des Feedbacks'
        context['feedback_count'] = Feedback.objects.count()
        context['pending_count'] = Feedback.objects.filter(status='pending').count()
        context['approved_count'] = Feedback.objects.filter(status='approved').count()
        context['rejected_count'] = Feedback.objects.filter(status='rejected').count()
        context['avg_rating'] = Feedback.objects.filter(status='approved').aggregate(avg=Avg('rating'))['avg'] or 0
        return context


class FeedbackDetailView(ContentAccessMixin, DashboardAccessMixin, DetailView):
    """Vue détail d'un feedback"""
    model = Feedback
    template_name = 'dashboard/feedbacks/detail.html'
    context_object_name = 'feedback'
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['page_title'] = f"Feedback - {self.object.name}"
        return context


class FeedbackApproveView(ContentAccessMixin, DashboardAccessMixin, View):
    """Approuver un feedback"""
    def post(self, request, pk):
        feedback = get_object_or_404(Feedback, pk=pk)
        feedback.approve(request.user)
        messages.success(request, 'Feedback approuvé avec succès.')
        return redirect('dashboard:feedback_detail', pk=pk)


class FeedbackRejectView(ContentAccessMixin, DashboardAccessMixin, View):
    """Rejeter un feedback"""
    def post(self, request, pk):
        reason = request.POST.get('reason', '')
        feedback = get_object_or_404(Feedback, pk=pk)
        feedback.reject(reason)
        messages.warning(request, 'Feedback rejeté.')
        return redirect('dashboard:feedback_detail', pk=pk)


class FeedbackFeatureView(ContentAccessMixin, DashboardAccessMixin, View):
    """Marquer/désmarquer un feedback comme mis en avant"""
    def post(self, request, pk):
        feedback = get_object_or_404(Feedback, pk=pk)
        feedback.is_featured = not feedback.is_featured
        feedback.save()
        status_text = 'mis en avant' if feedback.is_featured else 'dé-mis en avant'
        messages.success(request, f'Feedback {status_text} avec succès.')
        return redirect('dashboard:feedback_detail', pk=pk)


class FeedbackDeleteView(ContentAccessMixin, DashboardAccessMixin, DeleteView):
    model = Feedback
    success_url = reverse_lazy('dashboard:feedback_list')

    def delete(self, request, *args, **kwargs):
        messages.success(request, 'Feedback supprimé avec succès.')
        return super().delete(request, *args, **kwargs)


# ==================== JOB APPLICATIONS ====================

class JobApplicationListView(CRMAccessMixin, DashboardAccessMixin, ListView):
    """Liste de toutes les candidatures emploi/stage"""
    model = JobApplication
    template_name = 'dashboard/careers/job_applications_list.html'
    context_object_name = 'applications'
    paginate_by = 25
    
    def get_queryset(self):
        queryset = JobApplication.objects.all().order_by('-created_at')
        
        # Filter by status
        status = self.request.GET.get('status')
        if status:
            queryset = queryset.filter(status=status)
        
        # Filter by type
        app_type = self.request.GET.get('type')
        if app_type:
            queryset = queryset.filter(application_type=app_type)
        
        # Filter by assigned
        assigned = self.request.GET.get('assigned')
        if assigned == 'unassigned':
            queryset = queryset.filter(assigned_to__isnull=True)
        elif assigned == 'assigned':
            queryset = queryset.filter(assigned_to__isnull=False)

        # Filter by listing title from job listing detail links
        position = self.request.GET.get('position')
        if position:
            job = JobListing.objects.filter(pk=position).first()
            if job:
                queryset = queryset.filter(desired_position__iexact=job.title)
        
        # Search
        search = self.request.GET.get('search')
        if search:
            queryset = queryset.filter(
                Q(full_name__icontains=search) | 
                Q(email__icontains=search) | 
                Q(desired_position__icontains=search)
            )
        
        return queryset
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['page_title'] = 'Candidatures'
        context['total_applications'] = JobApplication.objects.count()
        context['new_applications'] = JobApplication.objects.filter(status='new').count()
        context['screening'] = JobApplication.objects.filter(status='screening').count()
        context['interview'] = JobApplication.objects.filter(status='interview').count()
        context['accepted'] = JobApplication.objects.filter(status='accepted').count()
        context['rejected'] = JobApplication.objects.filter(status='rejected').count()
        context['unassigned'] = JobApplication.objects.filter(assigned_to__isnull=True).count()
        return context


class JobApplicationDetailView(CRMAccessMixin, DashboardAccessMixin, DetailView):
    """Détail d'une candidature avec possibilité de mise à jour"""
    model = JobApplication
    template_name = 'dashboard/careers/job_application_detail.html'
    context_object_name = 'application'
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['page_title'] = f'Candidature: {self.object.full_name}'
        context['staff_users'] = User.objects.filter(is_staff=True)
        return context
    
    def post(self, request, pk):
        """Handle status and assignment updates"""
        application = self.get_object()
        
        if 'status' in request.POST:
            application.status = request.POST.get('status')
            application.save()
            messages.success(request, 'Statut mis à jour.')
        
        if 'assigned_to' in request.POST:
            user_id = request.POST.get('assigned_to')
            if user_id:
                application.assigned_to = User.objects.get(pk=user_id)
            else:
                application.assigned_to = None
            application.save()
            messages.success(request, 'Attribution mise à jour.')
        
        if 'notes' in request.POST:
            application.notes = request.POST.get('notes')
            application.save()
            messages.success(request, 'Notes enregistrées.')
        
        return redirect('dashboard:job_application_detail', pk=pk)


class JobApplicationDeleteView(CRMAccessMixin, DashboardAccessMixin, DeleteView):
    """Archiver/supprimer une candidature"""
    model = JobApplication
    template_name = 'dashboard/careers/job_application_confirm_delete.html'
    success_url = reverse_lazy('dashboard:job_applications')
    
    def delete(self, request, *args, **kwargs):
        application = self.get_object()
        application.status = 'archived'
        application.save()
        messages.warning(request, f'Candidature de {application.full_name} archivée.')
        return redirect(self.success_url)


# ==================== JOB LISTINGS ====================

class JobListingListView(CRMAccessMixin, DashboardAccessMixin, ListView):
    """Liste des offres d'emploi"""
    model = JobListing
    template_name = 'dashboard/careers/job_listings_list.html'
    context_object_name = 'jobs'
    paginate_by = 25
    
    def get_queryset(self):
        queryset = JobListing.objects.all().order_by('-published_at', '-created_at')
        
        # Filter by status
        status = self.request.GET.get('status')
        if status:
            queryset = queryset.filter(status=status)
        
        # Filter by job type
        job_type = self.request.GET.get('job_type')
        if job_type:
            queryset = queryset.filter(job_type=job_type)
        
        # Search
        search = self.request.GET.get('search')
        if search:
            queryset = queryset.filter(
                Q(title__icontains=search) | 
                Q(description__icontains=search) | 
                Q(service_pole__icontains=search)
            )
        
        return queryset
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['page_title'] = 'Offres d\'Emploi'
        context['total_jobs'] = JobListing.objects.count()
        context['published_jobs'] = JobListing.objects.filter(status='published').count()
        context['draft_jobs'] = JobListing.objects.filter(status='draft').count()
        context['closed_jobs'] = JobListing.objects.filter(status='closed').count()

        for job in context.get('object_list', []):
            job.current_application_count = JobApplication.objects.filter(
                desired_position__iexact=job.title
            ).count()

        return context


class JobListingCreateView(CRMAccessMixin, DashboardAccessMixin, CreateView):
    """Créer une nouvelle offre d'emploi"""
    model = JobListing
    template_name = 'dashboard/careers/job_listing_form.html'

    def get_form_class(self):
        from website.forms import JobListingForm
        return JobListingForm
    
    def form_valid(self, form):
        messages.success(self.request, 'Offre créée!')
        return super().form_valid(form)
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['page_title'] = 'Créer une Offre d\'Emploi'
        return context

    def get_success_url(self):
        return reverse_lazy('dashboard:job_listing_detail', kwargs={'pk': self.object.pk})


class JobListingUpdateView(CRMAccessMixin, DashboardAccessMixin, UpdateView):
    """Modifier une offre d'emploi"""
    model = JobListing
    template_name = 'dashboard/careers/job_listing_form.html'

    def get_form_class(self):
        from website.forms import JobListingForm
        return JobListingForm
    
    def form_valid(self, form):
        messages.success(self.request, 'Offre mise à jour!')
        return super().form_valid(form)
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['page_title'] = f'Modifier: {self.object.title}'
        return context

    def get_success_url(self):
        return reverse_lazy('dashboard:job_listing_detail', kwargs={'pk': self.object.pk})


class JobListingDetailView(CRMAccessMixin, DashboardAccessMixin, DetailView):
    """Détail d'une offre d'emploi avec statistiques"""
    model = JobListing
    template_name = 'dashboard/careers/job_listing_detail.html'
    context_object_name = 'job'
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['page_title'] = f'Offre: {self.object.title}'
        context['applications'] = JobApplication.objects.filter(
            desired_position__icontains=self.object.title
        ).order_by('-created_at')[:10]
        context['application_count'] = JobApplication.objects.filter(
            desired_position__icontains=self.object.title
        ).count()
        return context

    def post(self, request, *args, **kwargs):
        self.object = self.get_object()
        next_status = request.POST.get('status')
        allowed_statuses = {choice[0] for choice in JobListing.STATUS_CHOICES}

        if next_status in allowed_statuses:
            self.object.status = next_status
            self.object.save(update_fields=['status', 'published_at', 'updated_at'])
            messages.success(request, 'Statut de l\'offre mis à jour.')
        else:
            messages.error(request, 'Statut demandé invalide.')

        return redirect('dashboard:job_listing_detail', pk=self.object.pk)


class JobListingDeleteView(CRMAccessMixin, DashboardAccessMixin, DeleteView):
    """Archiver/supprimer une offre d'emploi"""
    model = JobListing
    template_name = 'dashboard/careers/job_listing_confirm_delete.html'
    success_url = reverse_lazy('dashboard:job_listings')

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['application_count'] = JobApplication.objects.filter(
            desired_position__iexact=self.object.title
        ).count()
        return context
    
    def delete(self, request, *args, **kwargs):
        job = self.get_object()
        job.status = 'archived'
        job.save()
        messages.warning(request, f'Offre \"{job.title}\" archivée.')
        return redirect(self.success_url)


class JobListingQuestionsView(CRMAccessMixin, DashboardAccessMixin, UpdateView):
    """Gérer les questions personnalisées d'une offre d'emploi"""
    model = JobListing
    template_name = 'dashboard/careers/job_listing_questions.html'
    fields = []
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['page_title'] = f'Questions: {self.object.title}'
        from website.forms import JobListingQuestionsForm
        
        # Load current questions if they exist
        initial_data = {}
        if self.object.questions:
            import json
            initial_data['questions_json'] = json.dumps(self.object.questions, indent=2)
        
        if self.request.POST:
            context['form'] = JobListingQuestionsForm(self.request.POST)
        else:
            context['form'] = JobListingQuestionsForm(initial=initial_data)
        
        return context
    
    def post(self, request, *args, **kwargs):
        from website.forms import JobListingQuestionsForm
        self.object = self.get_object()
        form = JobListingQuestionsForm(request.POST)
        
        if form.is_valid():
            questions_data = form.cleaned_data['questions_json']
            self.object.questions = questions_data if questions_data else {}
            self.object.save()
            
            messages.success(request, 'Questions mises à jour avec succès!')
            return redirect('dashboard:job_listing_detail', pk=self.object.pk)
        else:
            context = self.get_context_data()
            context['form'] = form
            return self.render_to_response(context)
    
    def get_success_url(self):
        return reverse_lazy('dashboard:job_listing_detail', kwargs={'pk': self.object.pk})



# ─── Messagerie interne ─────────────────────────────────────────────

class InboxView(DashboardAccessMixin, ListView):
    """Boîte de réception — conversations de l'utilisateur"""
    template_name = 'dashboard/messaging/inbox.html'
    context_object_name = 'conversations'
    paginate_by = 20

    def get_queryset(self):
        user = self.request.user
        conversations = user.conversations.prefetch_related('participants')
        if user.can_access_internship_portal:
            mentor_users = User.objects.filter(mentor_profile__interns__user=user)
            conversations = conversations.filter(participants__in=mentor_users)
        return conversations.order_by('-updated_at')

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['page_title'] = 'Boîte de réception'
        user = self.request.user
        for c in context['conversations']:
            c.unread = c.messages.exclude(sender=user).filter(is_read=False).count()
        return context


class ConversationDetailView(DashboardAccessMixin, DetailView):
    """Détail d'une conversation avec ses messages"""
    template_name = 'dashboard/messaging/conversation_detail.html'
    context_object_name = 'conversation'

    def get_queryset(self):
        return self.request.user.conversations.prefetch_related(
            'messages', 'messages__sender', 'participants'
        )

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['page_title'] = self.object.subject or 'Conversation'
        context['form'] = MessageForm()
        # Mark unread messages as read
        self.object.messages.exclude(sender=self.request.user).filter(is_read=False).update(is_read=True)
        return context

    def post(self, request, pk):
        conversation = self.get_object()
        form = MessageForm(request.POST)
        if form.is_valid():
            Message.objects.create(
                conversation=conversation,
                sender=request.user,
                body=form.cleaned_data['body'],
            )
        return redirect('dashboard:conversation_detail', pk=conversation.pk)


class ConversationCreateView(DashboardAccessMixin, CreateView):
    """Nouvelle conversation"""
    model = Conversation
    form_class = ConversationForm
    template_name = 'dashboard/messaging/conversation_form.html'

    def dispatch(self, request, *args, **kwargs):
        if request.user.can_access_internship_portal:
            messages.error(request, "Les stagiaires ne peuvent discuter qu'avec leur superviseur.")
            return redirect('internships:applicant_dashboard')
        return super().dispatch(request, *args, **kwargs)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['page_title'] = 'Nouvelle conversation'
        return context

    def form_valid(self, form):
        conversation = form.save()
        conversation.participants.add(self.request.user)
        return redirect('dashboard:conversation_detail', pk=conversation.pk)


class ConversationDeleteView(DashboardAccessMixin, DeleteView):
    """Quitter / supprimer une conversation"""
    template_name = 'dashboard/messaging/conversation_confirm_delete.html'
    context_object_name = 'conversation'

    def get_queryset(self):
        return self.request.user.conversations.all()

    def get_success_url(self):
        return reverse_lazy('dashboard:inbox')

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['page_title'] = 'Supprimer la conversation'
        return context

    def delete(self, request, *args, **kwargs):
        conversation = self.get_object()
        conversation.participants.remove(request.user)
        messages.success(request, 'Vous avez quitté la conversation.')
        return redirect(self.get_success_url())


# ========== MISSING DETAIL VIEWS ==========


class PaymentDetailView(FinanceAccessMixin, DashboardAccessMixin, DetailView):
    model = Payment
    template_name = 'dashboard/finance/payment_detail.html'
    context_object_name = 'payment'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['page_title'] = f'Paiement #{self.object.pk}'
        return context


class ExpenseDetailView(FinanceAccessMixin, DashboardAccessMixin, DetailView):
    model = Expense
    template_name = 'dashboard/finance/expense_detail.html'
    context_object_name = 'expense'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['page_title'] = f'Dépense #{self.object.pk}'
        return context


# ========== External Transactions ==========

class ExternalTransactionListView(FinanceAccessMixin, DashboardAccessMixin, ListView):
    model = ExternalTransaction
    template_name = 'dashboard/finance/external_list.html'
    context_object_name = 'transactions'
    paginate_by = 20

    def get_queryset(self):
        qs = ExternalTransaction.objects.select_related('created_by').order_by('-transaction_date')

        ttype = self.request.GET.get('type')
        if ttype:
            qs = qs.filter(transaction_type=ttype)

        category = self.request.GET.get('category')
        if category:
            qs = qs.filter(category=category)

        search = self.request.GET.get('search')
        if search:
            qs = qs.filter(
                Q(description__icontains=search) |
                Q(counterparty_name__icontains=search) |
                Q(reference__icontains=search)
            )

        status = self.request.GET.get('status')
        if status:
            qs = qs.filter(status=status)

        if self.request.GET.get('overdue') == '1':
            qs = qs.filter(
                status__in=['pending', 'partial'],
                due_date__lt=timezone.now().date(),
            )

        return qs

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['page_title'] = 'Transactions externes'
        total_income = ExternalTransaction.objects.filter(transaction_type='income').aggregate(total=Sum('amount'))['total'] or 0
        total_expense = ExternalTransaction.objects.filter(transaction_type='expense').aggregate(total=Sum('amount'))['total'] or 0
        debts = ExternalTransaction.objects.filter(category__in=['loan', 'debt', 'supplier_invoice', 'subscription'], status__in=['pending', 'partial'])
        receivables = ExternalTransaction.objects.filter(category='receivable', status__in=['pending', 'partial'])
        overdue_items = [
            tx for tx in ExternalTransaction.objects.filter(status__in=['pending', 'partial']).exclude(due_date__isnull=True)
            if tx.is_overdue
        ]
        context['total_income'] = total_income
        context['total_expense'] = total_expense
        context['net_balance'] = total_income - total_expense
        context['total_debts'] = sum(tx.outstanding_amount for tx in debts)
        context['total_receivables'] = sum(tx.outstanding_amount for tx in receivables)
        context['overdue_total'] = sum(tx.outstanding_amount for tx in overdue_items)
        context['overdue_count'] = len(overdue_items)
        context['categories'] = ExternalTransaction.CATEGORY_CHOICES
        context['statuses'] = ExternalTransaction.STATUS_CHOICES
        return context


class ExternalTransactionDetailView(FinanceAccessMixin, DashboardAccessMixin, DetailView):
    model = ExternalTransaction
    template_name = 'dashboard/finance/external_detail.html'
    context_object_name = 'transaction'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['page_title'] = self.object.description
        return context


class ExternalTransactionCreateView(FinanceAccessMixin, DashboardAccessMixin, CreateView):
    model = ExternalTransaction
    form_class = ExternalTransactionForm
    template_name = 'dashboard/finance/external_form.html'
    success_url = reverse_lazy('dashboard:external_list')

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['page_title'] = 'Nouvelle transaction externe'
        return context

    def form_valid(self, form):
        form.instance.created_by = self.request.user
        messages.success(self.request, 'Transaction enregistrée avec succès.')
        return super().form_valid(form)


class ExternalTransactionUpdateView(FinanceAccessMixin, DashboardAccessMixin, UpdateView):
    model = ExternalTransaction
    form_class = ExternalTransactionForm
    template_name = 'dashboard/finance/external_form.html'
    success_url = reverse_lazy('dashboard:external_list')

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['page_title'] = 'Modifier la transaction externe'
        return context

    def form_valid(self, form):
        messages.success(self.request, 'Transaction mise à jour avec succès.')
        return super().form_valid(form)


class ExternalTransactionDeleteView(FinanceAccessMixin, DashboardAccessMixin, DeleteView):
    model = ExternalTransaction
    template_name = 'dashboard/finance/confirm_delete.html'
    success_url = reverse_lazy('dashboard:external_list')

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['cancel_url'] = reverse_lazy('dashboard:external_detail', kwargs={'pk': self.object.pk})
        return context

    def delete(self, request, *args, **kwargs):
        messages.success(request, 'Transaction supprimée avec succès.')
        return super().delete(request, *args, **kwargs)


# ========== Bilan Comptable ==========

class BalanceSheetView(FinanceAccessMixin, DashboardAccessMixin, TemplateView):
    template_name = 'dashboard/finance/balance_sheet.html'

    def _ohada_entries(self, queryset):
        """Aggregate accounting entries by OHADA account code."""
        from collections import defaultdict
        ledger = defaultdict(lambda: {'debit': 0, 'credit': 0, 'label': ''})
        for obj in queryset:
            for entry in obj.accounting_entries:
                code = entry['account']
                ledger[code]['debit'] += entry['debit']
                ledger[code]['credit'] += entry['credit']
                if not ledger[code]['label']:
                    from finance.ohada import account_label
                    ledger[code]['label'] = entry.get('label') or account_label(code) or code
        return dict(ledger)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        today = timezone.now().date()

        # --- Revenue from paid invoices ---
        paid_invoices = Invoice.objects.filter(status=InvoiceStatus.PAID)
        revenue_from_invoices = paid_invoices.aggregate(total=Sum('amount'))['total'] or 0

        # --- External income ---
        external_income = ExternalTransaction.objects.filter(
            transaction_type='income'
        ).aggregate(total=Sum('amount'))['total'] or 0

        # --- Total revenue ---
        total_revenue = revenue_from_invoices + external_income

        # --- Expenses ---
        total_expenses = Expense.objects.aggregate(total=Sum('amount'))['total'] or 0
        external_expense = ExternalTransaction.objects.filter(
            transaction_type='expense'
        ).aggregate(total=Sum('amount'))['total'] or 0
        total_charges = total_expenses + external_expense

        # --- Net result ---
        net_result = total_revenue - total_charges

        # --- Receivables and debts ---
        unpaid = Invoice.objects.exclude(status__in=[InvoiceStatus.PAID, InvoiceStatus.CANCELLED])
        external_receivables_qs = ExternalTransaction.objects.filter(category='receivable', status__in=['pending', 'partial'])
        debts_qs = ExternalTransaction.objects.filter(
            category__in=['loan', 'debt', 'supplier_invoice', 'subscription'],
            status__in=['pending', 'partial'],
        )
        receivables = sum(inv.total_amount for inv in unpaid) + sum(tx.outstanding_amount for tx in external_receivables_qs)
        debts_total = sum(tx.outstanding_amount for tx in debts_qs)

        # --- OHADA breakdown ---
        invoice_ledger = self._ohada_entries(paid_invoices.prefetch_related('line_items'))
        expense_ledger = self._ohada_entries(Expense.objects.all())
        payment_ledger = self._ohada_entries(Payment.objects.all())

        # --- External transactions as OHADA entries ---
        ext_entries = {}
        for tx in ExternalTransaction.objects.all():
            code = tx.ohada_account_code or '471'
            if code not in ext_entries:
                ext_entries[code] = {'debit': Decimal('0.00'), 'credit': Decimal('0.00'), 'label': tx.ohada_account_label or code}
            if tx.transaction_type == 'income':
                ext_entries[code]['credit'] += tx.amount
            else:
                ext_entries[code]['debit'] += tx.amount

        # --- Merge all ledgers ---
        all_codes = set(list(invoice_ledger.keys()) + list(expense_ledger.keys()) +
                       list(payment_ledger.keys()) + list(ext_entries.keys()))
        combined = {}
        for code in all_codes:
            combined[code] = {
                'debit': (
                    invoice_ledger.get(code, {}).get('debit', 0) +
                    expense_ledger.get(code, {}).get('debit', 0) +
                    payment_ledger.get(code, {}).get('debit', 0) +
                    ext_entries.get(code, {}).get('debit', 0)
                ),
                'credit': (
                    invoice_ledger.get(code, {}).get('credit', 0) +
                    expense_ledger.get(code, {}).get('credit', 0) +
                    payment_ledger.get(code, {}).get('credit', 0) +
                    ext_entries.get(code, {}).get('credit', 0)
                ),
                'label': (
                    invoice_ledger.get(code, {}).get('label', '') or
                    expense_ledger.get(code, {}).get('label', '') or
                    payment_ledger.get(code, {}).get('label', '') or
                    ext_entries.get(code, {}).get('label', '') or
                    code
                ),
            }

        from finance.ohada import OHADA_ACCOUNTS
        CLASSIFICATION = {
            '2': 'ACTIF IMMOBILISÉ',
            '3': 'ACTIF CIRCULANT',
            '4': 'PASSIF (Dettes)',
            '5': 'TRÉSORERIE',
            '6': 'CHARGES',
            '7': 'PRODUITS',
            '1': 'CAPITAUX PROPRES',
        }

        sections = {}
        for code, data in sorted(combined.items()):
            prefix = code[0] if code else '8'
            section = CLASSIFICATION.get(prefix, 'AUTRES')
            if section not in sections:
                sections[section] = []
            sections[section].append({'code': code, **data})

        context.update({
            'page_title': 'Bilan Comptable',
            'total_revenue': total_revenue,
            'revenue_from_invoices': revenue_from_invoices,
            'external_income': external_income,
            'total_charges': total_charges,
            'expenses_recorded': total_expenses,
            'external_expense': external_expense,
            'net_result': net_result,
            'receivables': receivables,
            'debts_total': debts_total,
            'sections': sections,
            'now': today,
        })
        return context


class BalanceSheetPDFView(FinanceAccessMixin, DashboardAccessMixin, View):
    """Génération PDF du bilan comptable - Version web"""
    def get(self, request):
        today = timezone.now().date()

        paid_invoices = Invoice.objects.filter(status=InvoiceStatus.PAID)
        revenue_from_invoices = paid_invoices.aggregate(total=Sum('amount'))['total'] or 0
        external_income = ExternalTransaction.objects.filter(
            transaction_type='income'
        ).aggregate(total=Sum('amount'))['total'] or 0
        total_revenue = revenue_from_invoices + external_income
        total_expenses = Expense.objects.aggregate(total=Sum('amount'))['total'] or 0
        external_expense = ExternalTransaction.objects.filter(
            transaction_type='expense'
        ).aggregate(total=Sum('amount'))['total'] or 0
        total_charges = total_expenses + external_expense
        net_result = total_revenue - total_charges
        unpaid = Invoice.objects.exclude(status__in=[InvoiceStatus.PAID, InvoiceStatus.CANCELLED])
        external_receivables_qs = ExternalTransaction.objects.filter(category='receivable', status__in=['pending', 'partial'])
        debts_qs = ExternalTransaction.objects.filter(
            category__in=['loan', 'debt', 'supplier_invoice', 'subscription'],
            status__in=['pending', 'partial'],
        )
        receivables = sum(inv.total_amount for inv in unpaid) + sum(tx.outstanding_amount for tx in external_receivables_qs)
        debts_total = sum(tx.outstanding_amount for tx in debts_qs)

        def ohada_entries(queryset):
            from collections import defaultdict
            ledger = defaultdict(lambda: {'debit': 0, 'credit': 0, 'label': ''})
            for obj in queryset:
                for entry in obj.accounting_entries:
                    code = entry['account']
                    ledger[code]['debit'] += entry['debit']
                    ledger[code]['credit'] += entry['credit']
                    if not ledger[code]['label']:
                        from finance.ohada import account_label
                        ledger[code]['label'] = entry.get('label') or account_label(code) or code
            return dict(ledger)

        invoice_ledger = ohada_entries(paid_invoices.prefetch_related('line_items'))
        expense_ledger = ohada_entries(Expense.objects.all())
        payment_ledger = ohada_entries(Payment.objects.all())

        ext_entries = {}
        for tx in ExternalTransaction.objects.all():
            code = tx.ohada_account_code or '471'
            if code not in ext_entries:
                ext_entries[code] = {'debit': Decimal('0.00'), 'credit': Decimal('0.00'), 'label': tx.ohada_account_label or code}
            if tx.transaction_type == 'income':
                ext_entries[code]['credit'] += tx.amount
            else:
                ext_entries[code]['debit'] += tx.amount

        all_codes = set(list(invoice_ledger.keys()) + list(expense_ledger.keys()) +
                       list(payment_ledger.keys()) + list(ext_entries.keys()))
        combined = {}
        for code in all_codes:
            combined[code] = {
                'debit': (
                    invoice_ledger.get(code, {}).get('debit', 0) +
                    expense_ledger.get(code, {}).get('debit', 0) +
                    payment_ledger.get(code, {}).get('debit', 0) +
                    ext_entries.get(code, {}).get('debit', 0)
                ),
                'credit': (
                    invoice_ledger.get(code, {}).get('credit', 0) +
                    expense_ledger.get(code, {}).get('credit', 0) +
                    payment_ledger.get(code, {}).get('credit', 0) +
                    ext_entries.get(code, {}).get('credit', 0)
                ),
                'label': (
                    invoice_ledger.get(code, {}).get('label', '') or
                    expense_ledger.get(code, {}).get('label', '') or
                    payment_ledger.get(code, {}).get('label', '') or
                    ext_entries.get(code, {}).get('label', '') or code
                ),
            }

        CLASSIFICATION = {
            '2': 'ACTIF IMMOBILISÉ',
            '3': 'ACTIF CIRCULANT',
            '4': 'PASSIF (Dettes)',
            '5': 'TRÉSORERIE',
            '6': 'CHARGES',
            '7': 'PRODUITS',
            '1': 'CAPITAUX PROPRES',
        }

        sections = {}
        for code, data in sorted(combined.items()):
            prefix = code[0] if code else '8'
            section = CLASSIFICATION.get(prefix, 'AUTRES')
            if section not in sections:
                sections[section] = []
            sections[section].append({'code': code, **data})

        ctx = {
            'total_revenue': total_revenue,
            'revenue_from_invoices': revenue_from_invoices,
            'external_income': external_income,
            'total_charges': total_charges,
            'expenses_recorded': total_expenses,
            'external_expense': external_expense,
            'net_result': net_result,
            'receivables': receivables,
            'debts_total': debts_total,
            'sections': sections,
            'now': today,
        }

        from core.pdf_utils import WebPDFGenerator
        return WebPDFGenerator.render_from_template(
            'finance/balance_sheet_pdf.html',
            ctx,
            filename='bilan-comptable.pdf',
            request=request
        )


class PartnerDetailView(ContentAccessMixin, DashboardAccessMixin, DetailView):
    model = Partner
    template_name = 'dashboard/partners/detail.html'
    context_object_name = 'partner'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['page_title'] = self.object.name
        return context


class TestimonialDetailView(ContentAccessMixin, DashboardAccessMixin, DetailView):
    model = Testimonial
    template_name = 'dashboard/content/testimonial_detail.html'
    context_object_name = 'testimonial'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['page_title'] = f'Témoignage de {self.object.client_name}'
        return context


class TechnologyDetailView(ContentAccessMixin, DashboardAccessMixin, DetailView):
    model = Technology
    template_name = 'dashboard/content/technology_detail.html'
    context_object_name = 'technology'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['page_title'] = self.object.name
        return context


class PortfolioProjectDetailView(ContentAccessMixin, DashboardAccessMixin, DetailView):
    model = PortfolioProject
    template_name = 'dashboard/content/portfolio_detail.html'
    context_object_name = 'project'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['page_title'] = self.object.title
        return context


class LegalPageDetailView(ContentAccessMixin, DashboardAccessMixin, DetailView):
    model = LegalPage
    template_name = 'dashboard/content/legal_detail.html'
    context_object_name = 'legal_page'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['page_title'] = self.object.title
        return context


# ========== MISSING UPDATE VIEWS ==========


class NotificationUpdateView(UserManagementMixin, DashboardAccessMixin, UpdateView):
    model = Notification
    form_class = NotificationEditForm
    template_name = 'dashboard/notifications_form.html'
    success_url = reverse_lazy('dashboard:notifications')

    def get_queryset(self):
        return Notification.objects.filter(user=self.request.user)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['page_title'] = 'Modifier la notification'
        return context

    def form_valid(self, form):
        messages.success(self.request, 'Notification modifiée avec succès.')
        return super().form_valid(form)


# ========== Awards / Prix et Récompenses ==========

class AwardListView(FinanceAccessMixin, DashboardAccessMixin, ListView):
    model = Award
    template_name = 'dashboard/finance/awards_list.html'
    context_object_name = 'awards'
    paginate_by = 20

    def get_queryset(self):
        return Award.objects.all().order_by('-award_date')

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['page_title'] = 'Prix et récompenses'
        context['total_amount'] = Award.objects.aggregate(total=Sum('amount'))['total'] or 0
        context['count'] = Award.objects.count()
        return context


class AwardDetailView(FinanceAccessMixin, DashboardAccessMixin, DetailView):
    model = Award
    template_name = 'dashboard/finance/award_detail.html'
    context_object_name = 'award'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['page_title'] = self.object.title
        return context


class AwardCreateView(FinanceAccessMixin, DashboardAccessMixin, CreateView):
    model = Award
    form_class = AwardForm
    template_name = 'dashboard/finance/award_form.html'
    success_url = reverse_lazy('dashboard:award_list')

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['page_title'] = 'Ajouter un prix/récompense'
        context['action'] = 'create'
        return context

    def form_valid(self, form):
        form.instance.created_by = self.request.user
        messages.success(self.request, 'Prix/récompense ajouté avec succès.')
        return super().form_valid(form)


class AwardUpdateView(FinanceAccessMixin, DashboardAccessMixin, UpdateView):
    model = Award
    form_class = AwardForm
    template_name = 'dashboard/finance/award_form.html'
    success_url = reverse_lazy('dashboard:award_list')

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['page_title'] = 'Modifier le prix/récompense'
        context['action'] = 'update'
        return context

    def form_valid(self, form):
        messages.success(self.request, 'Prix/récompense modifié avec succès.')
        return super().form_valid(form)


class AwardDeleteView(FinanceAccessMixin, DashboardAccessMixin, DeleteView):
    model = Award
    template_name = 'dashboard/finance/confirm_delete.html'
    success_url = reverse_lazy('dashboard:award_list')

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['cancel_url'] = reverse_lazy('dashboard:award_detail', kwargs={'pk': self.object.pk})
        return context

    def delete(self, request, *args, **kwargs):
        messages.success(request, 'Prix/récompense supprimé avec succès.')
        return super().delete(request, *args, **kwargs)
