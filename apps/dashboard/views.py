from django.shortcuts import render, redirect, get_object_or_404
from apps.core.mixins import SafeDeleteMixin
from django.contrib.auth.mixins import LoginRequiredMixin, UserPassesTestMixin
from django.views.generic import TemplateView, ListView, DetailView, CreateView, UpdateView, DeleteView, FormView, View
from django.urls import reverse, reverse_lazy
from django.contrib import messages
from django import forms
from django.db.models import ProtectedError, Sum, Count, Q, Avg, F, Value, CharField, OuterRef, Subquery, IntegerField
from django.db.models.functions import TruncDate, Coalesce
from django.db import transaction
from django.core.exceptions import PermissionDenied, SuspiciousOperation, ValidationError
from django.core.paginator import Paginator
from django.utils import timezone
from django.utils.functional import cached_property
from django.utils.html import format_html
from django.utils.dateparse import parse_date
from django.http import HttpResponse
from django.template.loader import render_to_string
from datetime import timedelta
from decimal import Decimal
import logging
import csv
import json

from apps.clients.models import Client
from apps.projects.models import Project
from apps.finance.models import Invoice, Payment, Expense, FinancialReport
from apps.finance.services import EXPENSE_TRANSACTION_CATEGORIES, InvoiceService
from apps.finance.reporting import build_management_report
from apps.finance.models import Proforma
from apps.services.models import Service, ServiceCarousel
from apps.dashboard.models import Notification, TeamReportHistory, Conversation, Message, Visite
from apps.notifications.models import Category
from apps.notifications.services import push
from apps.dashboard.tracking import filter_public_visits
from apps.website.models import (
    Contact, Quote, SiteSettings, Partner, Feedback, NewsletterSubscription,
    HomePage, Testimonial, TeamMember, Technology, PortfolioProject, LegalPage,
    Newsletter, NewsletterLog, JobListing, JobApplication,
)
from apps.website.forms import JobListingForm, JobListingQuestionsForm
from apps.accounts.models import User
from apps.finance.models import ExternalTransaction, Award
from apps.access.services import can_administer, require_administer, set_account_active
from apps.work.services import managed_projects, visible_projects
from .forms import (ClientForm, ProjectForm, InvoiceForm, PaymentForm, ExpenseForm, ProformaForm,
                    ServiceForm, ServiceCarouselForm, PartnerForm, UserCreateForm, UserUpdateForm,
                    HomePageForm, TestimonialForm, TeamMemberForm, TechnologyForm,
                    PortfolioProjectForm, LegalPageForm, NewsletterForm, ConversationForm, MessageForm,
                    AwardForm, ManualNotificationForm)
from .bulk_views import (
    NotificationBulkDeleteView as BaseNotificationBulkDeleteView,
    NotificationBulkMarkReadView as BaseNotificationBulkMarkReadView,
)
from apps.core.notifications.email import email_backend_can_send
from apps.finance.forms import (
    InvoiceForm as FinanceInvoiceForm,
    ProformaForm as FinanceProformaForm,
    ExternalTransactionForm,
    InvoiceLineItemFormSet,
    ProformaLineItemFormSet,
)
from apps.core.status import InvoiceStatus
from apps.core.status.enums import get_allowed_transitions

logger = logging.getLogger(__name__)


class ConversationListView(LoginRequiredMixin, ListView):
    model = Conversation
    template_name = 'dashboard/messaging/inbox.html'
    context_object_name = 'conversations'
    paginate_by = 30

    def get_queryset(self):
        return super().get_queryset().filter(participants=self.request.user).prefetch_related('participants')


class ConversationCreateView(LoginRequiredMixin, CreateView):
    model = Conversation
    form_class = ConversationForm
    template_name = 'dashboard/messaging/conversation_form.html'
    success_url = reverse_lazy('dashboard:inbox')

    def form_valid(self, form):
        response = super().form_valid(form)
        self.object.participants.add(self.request.user)
        return response


class ConversationDetailView(LoginRequiredMixin, DetailView):
    model = Conversation
    template_name = 'dashboard/messaging/conversation_detail.html'
    context_object_name = 'conversation'

    def get_queryset(self):
        return super().get_queryset().filter(participants=self.request.user).prefetch_related('messages__sender')

    def post(self, request, *args, **kwargs):
        self.object = self.get_object()
        form = MessageForm(request.POST)
        if form.is_valid():
            message = form.save(commit=False)
            message.conversation = self.object
            message.sender = request.user
            message.save()
            # Subject only: the text would show on a locked screen.
            push(self.object.participants.exclude(pk=request.user.pk).values_list('pk', flat=True),
                 f'Message de {request.user.get_full_name() or request.user.username}', str(self.object),
                 category=Category.MESSAGE, link=reverse('dashboard:conversation_detail', args=[self.object.pk]))
            return redirect('dashboard:conversation_detail', pk=self.object.pk)
        return self.render_to_response(self.get_context_data(form=form))

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context.setdefault('form', MessageForm())
        return context


class ConversationDeleteView(LoginRequiredMixin, DeleteView):
    model = Conversation
    success_url = reverse_lazy('dashboard:inbox')

    def get_queryset(self):
        return super().get_queryset().filter(participants=self.request.user)


class ConversationBulkDeleteView(LoginRequiredMixin, View):
    def post(self, request):
        Conversation.objects.filter(
            pk__in=request.POST.getlist('conversation_ids'),
            participants=request.user,
        ).delete()
        return redirect('dashboard:inbox')


class ExternalTransactionAccessMixin(LoginRequiredMixin, UserPassesTestMixin):
    def test_func(self):
        return self.request.user.is_authenticated and self.request.user.can_manage_finance


class TransactionListView(ExternalTransactionAccessMixin, ListView):
    template_name = 'dashboard/finance/transactions.html'
    context_object_name = 'transactions'
    paginate_by = 20

    def get_queryset(self):
        source = self.request.GET.get('source', '')
        if source not in ('', 'expense', 'external'):
            raise SuspiciousOperation('Source de transaction invalide')
        search = self.request.GET.get('search', '').strip()
        expenses = Expense.objects.all()
        external = ExternalTransaction.objects.all()
        if search:
            expenses = expenses.filter(description__icontains=search)
            external = external.filter(
                Q(description__icontains=search) | Q(reference__icontains=search)
                | Q(counterparty_name__icontains=search)
            )
        expenses = expenses.order_by().values(
            row_id=F('pk'), row_date=F('expense_date'), row_description=F('description'),
            row_amount=F('amount'), row_category=F('category'),
            row_type=Value('expense', output_field=CharField()),
            row_source=Value('expense', output_field=CharField()),
            row_status=Value('recorded', output_field=CharField()),
        )
        external = external.order_by().values(
            row_id=F('pk'), row_date=F('transaction_date'), row_description=F('description'),
            row_amount=F('amount'), row_category=F('category'), row_type=F('transaction_type'),
            row_source=Value('external', output_field=CharField()), row_status=F('status'),
        )
        if source == 'expense':
            return expenses.order_by('-row_date', '-row_id')
        if source == 'external':
            return external.order_by('-row_date', '-row_id')
        return expenses.union(external, all=True).order_by('-row_date', 'row_source', '-row_id')

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        expense_labels = dict(Expense.EXPENSE_CATEGORY)
        external_labels = dict(ExternalTransaction.CATEGORY_CHOICES)
        status_labels = dict(ExternalTransaction.STATUS_CHOICES)
        for row in context['transactions']:
            labels = expense_labels if row['row_source'] == 'expense' else external_labels
            row['category_label'] = labels.get(row['row_category'], row['row_category'])
            row['status_label'] = (
                'Enregistrée' if row['row_source'] == 'expense'
                else status_labels.get(row['row_status'], row['row_status'])
            )
        params = self.request.GET.copy()
        params.pop('page', None)
        context['filter_query'] = params.urlencode()
        return context


class BalanceSheetPDFView(ExternalTransactionAccessMixin, View):
    def get(self, request):
        return HttpResponse(
            "Le bilan SYSCOHADA n'est pas disponible : les données comptables "
            "nécessaires à son établissement et à sa validation sont incomplètes.",
            content_type='text/plain; charset=utf-8',
            status=503,
        )


class ExternalTransactionListView(ExternalTransactionAccessMixin, ListView):
    model = ExternalTransaction
    template_name = 'dashboard/finance/external_list.html'
    context_object_name = 'transactions'
    paginate_by = 20

    def get_queryset(self):
        queryset = super().get_queryset().select_related('created_by')
        transaction_type = self.request.GET.get('type')
        category = self.request.GET.get('category')
        status = self.request.GET.get('status')
        search = self.request.GET.get('search')
        if transaction_type:
            queryset = queryset.filter(transaction_type=transaction_type)
        if category:
            queryset = queryset.filter(category=category)
        if status:
            queryset = queryset.filter(status=status)
        if search:
            queryset = queryset.filter(
                Q(description__icontains=search)
                | Q(counterparty_name__icontains=search)
                | Q(reference__icontains=search)
            )
        if self.request.GET.get('overdue') == '1':
            queryset = queryset.filter(
                due_date__lt=timezone.localdate(),
                status__in=('pending', 'partial'),
                paid_amount__lt=F('amount'),
            )
        return queryset

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        transactions = ExternalTransaction.objects.all()
        active_transactions = transactions.exclude(status='cancelled')
        open_transactions = active_transactions.filter(status__in=('pending', 'partial'))
        overdue_transactions = open_transactions.filter(
            due_date__lt=timezone.localdate(),
            paid_amount__lt=F('amount'),
        )
        context.update({
            'categories': ExternalTransaction.CATEGORY_CHOICES,
            'statuses': ExternalTransaction.STATUS_CHOICES,
            'total_income': active_transactions.filter(transaction_type='income').aggregate(total=Sum('amount'))['total'] or Decimal('0'),
            'total_expense': active_transactions.filter(transaction_type='expense').aggregate(total=Sum('amount'))['total'] or Decimal('0'),
            'total_debts': open_transactions.filter(transaction_type='expense').aggregate(
                total=Sum(F('amount') - F('paid_amount')),
            )['total'] or Decimal('0'),
            'total_receivables': open_transactions.filter(transaction_type='income').aggregate(
                total=Sum(F('amount') - F('paid_amount')),
            )['total'] or Decimal('0'),
        })
        context['net_balance'] = context['total_income'] - context['total_expense']
        overdue_summary = overdue_transactions.aggregate(
            total=Sum(F('amount') - F('paid_amount')),
            count=Count('pk'),
        )
        context['overdue_total'] = overdue_summary['total'] or Decimal('0')
        context['overdue_count'] = overdue_summary['count']
        return context


class ExternalTransactionDetailView(ExternalTransactionAccessMixin, DetailView):
    model = ExternalTransaction
    template_name = 'dashboard/finance/external_detail.html'
    context_object_name = 'transaction'


class ExternalTransactionCreateView(ExternalTransactionAccessMixin, CreateView):
    model = ExternalTransaction
    form_class = ExternalTransactionForm
    template_name = 'dashboard/finance/external_form.html'
    success_url = reverse_lazy('dashboard:external_list')

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['page_title'] = 'Nouvelle transaction'
        return context

    def form_valid(self, form):
        form.instance.created_by = self.request.user
        return super().form_valid(form)


class ExternalTransactionUpdateView(ExternalTransactionAccessMixin, UpdateView):
    model = ExternalTransaction
    form_class = ExternalTransactionForm
    template_name = 'dashboard/finance/external_form.html'
    success_url = reverse_lazy('dashboard:external_list')

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['page_title'] = 'Modifier la transaction'
        return context


class ExternalTransactionDeleteView(ExternalTransactionAccessMixin, DeleteView):
    model = ExternalTransaction
    template_name = 'dashboard/finance/confirm_delete.html'
    success_url = reverse_lazy('dashboard:external_list')

class FinanceReportFilterForm(forms.Form):
    start_date = forms.DateField(label='Du', widget=forms.DateInput(format='%Y-%m-%d', attrs={'type': 'date'}))
    end_date = forms.DateField(label='Au', widget=forms.DateInput(format='%Y-%m-%d', attrs={'type': 'date'}))

    def clean(self):
        data = super().clean()
        start, end = data.get('start_date'), data.get('end_date')
        if start and end:
            if end < start:
                raise forms.ValidationError('La date de fin doit suivre la date de début.')
            if (end.year - start.year) * 12 + end.month - start.month >= 120:
                raise forms.ValidationError('La période ne peut pas dépasser 120 mois calendaires.')
        return data


class BalanceSheetView(ExternalTransactionAccessMixin, TemplateView):
    template_name = 'dashboard/finance/balance_sheet.html'

    def get(self, request, *args, **kwargs):
        today = timezone.localdate()
        defaults = {'start_date': today.replace(month=1, day=1), 'end_date': today.replace(month=12, day=31)}
        form = FinanceReportFilterForm(request.GET if request.GET else None, initial=defaults)
        context = self.get_context_data(form=form)
        if request.GET and not form.is_valid():
            return self.render_to_response(context, status=400)
        dates = form.cleaned_data if request.GET else defaults
        context['report'] = build_management_report(dates['start_date'], dates['end_date'])
        context['page_title'] = 'Rapport financier'
        return self.render_to_response(context)


class AwardListView(ExternalTransactionAccessMixin, ListView):
    model = Award
    template_name = 'dashboard/finance/awards_list.html'
    context_object_name = 'awards'
    paginate_by = 20

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['count'] = Award.objects.count()
        context['total_amount'] = Award.objects.aggregate(total=Sum('amount'))['total'] or Decimal('0')
        return context


class AwardCreateView(ExternalTransactionAccessMixin, CreateView):
    model = Award
    form_class = AwardForm
    template_name = 'dashboard/finance/award_form.html'
    success_url = reverse_lazy('dashboard:award_list')
    extra_context = {'page_title': 'Ajouter une récompense'}

    def form_valid(self, form):
        form.instance.created_by = self.request.user
        return super().form_valid(form)


class AwardDetailView(ExternalTransactionAccessMixin, DetailView):
    model = Award
    template_name = 'dashboard/finance/award_detail.html'
    context_object_name = 'award'


class AwardUpdateView(ExternalTransactionAccessMixin, UpdateView):
    model = Award
    form_class = AwardForm
    template_name = 'dashboard/finance/award_form.html'
    success_url = reverse_lazy('dashboard:award_list')
    extra_context = {'page_title': 'Modifier la récompense'}


class AwardDeleteView(ExternalTransactionAccessMixin, DeleteView):
    model = Award
    template_name = 'dashboard/finance/confirm_delete.html'
    success_url = reverse_lazy('dashboard:award_list')

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['cancel_url'] = reverse_lazy('dashboard:award_detail', kwargs={'pk': self.object.pk})
        return context


class CareerAccessMixin(LoginRequiredMixin, UserPassesTestMixin):
    def test_func(self):
        return self.request.user.allows('recruitment.manage_recruitment')


class JobApplicationListView(CareerAccessMixin, ListView):
    model = JobApplication
    template_name = 'dashboard/careers/job_applications_list.html'
    context_object_name = 'applications'
    paginate_by = 25

    def get_queryset(self):
        queryset = super().get_queryset().select_related('internship', 'assigned_to')
        search = self.request.GET.get('search', '').strip()
        if search:
            queryset = queryset.filter(Q(full_name__icontains=search) | Q(email__icontains=search))
        for param, field, choices in (
            ('status', 'status', JobApplication.STATUS_CHOICES),
            ('type', 'application_type', JobApplication.APPLICATION_TYPE_CHOICES),
        ):
            value = self.request.GET.get(param)
            if value in dict(choices):
                queryset = queryset.filter(**{field: value})
        position = self.request.GET.get('position')
        if position:
            if not position.isdigit():
                raise SuspiciousOperation('Identifiant de poste invalide.')
            job = get_object_or_404(JobListing, pk=position)
            queryset = queryset.filter(desired_position=job.title)
        return queryset

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['total_applications'] = JobApplication.objects.count()
        for status, key in [('new', 'new_applications'), ('interview', 'interview'), ('accepted', 'accepted')]:
            context[key] = JobApplication.objects.filter(status=status).count()
        return context


class JobApplicationDetailView(CareerAccessMixin, DetailView):
    model = JobApplication
    template_name = 'dashboard/careers/job_application_detail.html'
    context_object_name = 'application'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['staff_users'] = User.objects.filter(is_active=True, role__in=('admin', 'direction', 'project_manager', 'marketing'))
        return context

    def post(self, request, *args, **kwargs):
        application = self.get_object()
        action = request.POST.get('action')
        if action == 'update_status' and request.POST.get('status') in dict(JobApplication.STATUS_CHOICES):
            application.status = request.POST['status']
            application.save(update_fields=['status', 'updated_at'])
        elif action == 'update_notes':
            application.notes = request.POST.get('notes', '')
            application.save(update_fields=['notes', 'updated_at'])
        elif action == 'update_assigned':
            user_id = request.POST.get('assigned_to')
            if user_id and not user_id.isdigit():
                return HttpResponse('Identifiant de responsable invalide.', status=400)
            application.assigned_to = get_object_or_404(
                User, pk=user_id, is_active=True, role__in=('admin', 'direction', 'project_manager', 'marketing')
            ) if user_id else None
            application.save(update_fields=['assigned_to', 'updated_at'])
        else:
            return HttpResponse('Action ou statut invalide.', status=400)
        messages.success(request, 'Candidature mise à jour.')
        return redirect('dashboard:job_application_detail', pk=application.pk)


class JobApplicationArchiveView(CareerAccessMixin, View):
    def post(self, request, pk):
        application = get_object_or_404(JobApplication, pk=pk)
        application.status = 'archived'
        application.save(update_fields=['status', 'updated_at'])
        messages.success(request, 'Candidature archivée.')
        return redirect('dashboard:job_applications')


class JobListingListView(CareerAccessMixin, ListView):
    model = JobListing
    template_name = 'dashboard/careers/job_listings_list.html'
    context_object_name = 'jobs'
    paginate_by = 25

    def get_queryset(self):
        matching_applications = JobApplication.objects.filter(
            desired_position=OuterRef('title')
        ).order_by().values('desired_position').annotate(total=Count('pk')).values('total')
        queryset = super().get_queryset().annotate(
            matching_application_count=Coalesce(Subquery(matching_applications, output_field=IntegerField()), Value(0))
        )
        search = self.request.GET.get('search', '').strip()
        if search:
            queryset = queryset.filter(title__icontains=search)
        for field, choices in [('status', JobListing.STATUS_CHOICES), ('job_type', JobListing.JOB_TYPE_CHOICES)]:
            value = self.request.GET.get(field)
            if value in dict(choices):
                queryset = queryset.filter(**{field: value})
        return queryset

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        for status, key in [('published', 'published_jobs'), ('draft', 'draft_jobs'), ('closed', 'closed_jobs')]:
            context[key] = JobListing.objects.filter(status=status).count()
        return context


class JobListingCreateView(CareerAccessMixin, CreateView):
    model = JobListing
    form_class = JobListingForm
    template_name = 'dashboard/careers/job_listing_form.html'
    success_url = reverse_lazy('dashboard:job_listings')


class JobListingDetailView(CareerAccessMixin, DetailView):
    model = JobListing
    template_name = 'dashboard/careers/job_listing_detail.html'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['application_count'] = JobApplication.objects.filter(desired_position=self.object.title).count()
        return context

    def post(self, request, *args, **kwargs):
        job = self.get_object()
        status = request.POST.get('status')
        if status not in ('published', 'draft'):
            return HttpResponse('Statut invalide.', status=400)
        job.status = status
        job.save(update_fields=['status', 'published_at', 'updated_at'])
        messages.success(request, 'Statut de l’offre mis à jour.')
        return redirect('dashboard:job_listing_detail', pk=job.pk)


class JobListingUpdateView(CareerAccessMixin, UpdateView):
    model = JobListing
    form_class = JobListingForm
    template_name = 'dashboard/careers/job_listing_form.html'
    success_url = reverse_lazy('dashboard:job_listings')


class JobListingDeleteView(CareerAccessMixin, DetailView):
    model = JobListing
    template_name = 'dashboard/careers/job_listing_confirm_delete.html'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['application_count'] = JobApplication.objects.filter(desired_position=self.object.title).count()
        return context

    def post(self, request, *args, **kwargs):
        job = self.get_object()
        job.status = 'archived'
        job.save(update_fields=['status', 'updated_at'])
        messages.success(request, 'Offre archivée.')
        return redirect('dashboard:job_listings')


class JobListingQuestionsView(CareerAccessMixin, FormView):
    form_class = JobListingQuestionsForm
    template_name = 'dashboard/careers/job_listing_questions.html'

    @cached_property
    def job(self):
        return get_object_or_404(JobListing, pk=self.kwargs['pk'])

    def get_initial(self):
        return {'questions_json': json.dumps(self.job.questions, ensure_ascii=False, indent=2)}

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['job'] = self.job
        return context

    def form_valid(self, form):
        self.job.questions = form.cleaned_data['questions_json']
        self.job.save(update_fields=['questions', 'updated_at'])
        return redirect('dashboard:job_listing_detail', pk=self.job.pk)


class TrafficView(LoginRequiredMixin, UserPassesTestMixin, TemplateView):
    template_name = 'dashboard/traffic.html'

    def test_func(self):
        return self.request.user.can_manage_content

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        params = self.request.GET
        date_from = params.get('date_from', '').strip()
        date_to = params.get('date_to', '').strip()
        path = params.get('path', '').strip()
        country = params.get('country', '').strip()
        try:
            start = parse_date(date_from) if date_from else None
            end = parse_date(date_to) if date_to else None
        except ValueError as exc:
            raise SuspiciousOperation('Dates de filtre invalides') from exc
        if (date_from and not start) or (date_to and not end) or (start and end and start > end):
            raise SuspiciousOperation('Dates de filtre invalides')

        all_visits = filter_public_visits(Visite.objects.all())
        visits = all_visits
        if start:
            visits = visits.filter(date_visite__date__gte=start)
        if end:
            visits = visits.filter(date_visite__date__lte=end)
        if path:
            visits = visits.filter(page_url__icontains=path)
        if country:
            visits = visits.filter(country=country)

        today = timezone.localdate()
        recent_30 = all_visits.filter(date_visite__date__range=(today - timedelta(days=29), today))
        countries = visits.values('country', 'country_code').annotate(
            count=Count('pk'), visitors=Count('session_key', distinct=True)
        ).order_by('-count', 'country')
        daily = visits.annotate(day=TruncDate('date_visite')).values('day').annotate(
            count=Count('pk')
        ).order_by('day')
        chart = list(daily)
        query = params.copy()
        query.pop('page', None)
        page = Paginator(visits.order_by('-date_visite', '-pk'), 50).get_page(params.get('page'))
        context.update({
            'visits_today': all_visits.filter(date_visite__date=today).count(),
            'visits_7d': all_visits.filter(date_visite__date__range=(today - timedelta(days=6), today)).count(),
            'visits_30d': recent_30.count(),
            'unique_visitors_30d': recent_30.values('session_key').distinct().count(),
            'countries_count': visits.exclude(country='').values('country').distinct().count(),
            'unknown_country_count': visits.filter(country='').count(),
            'country_options': all_visits.exclude(country='').order_by('country').values_list('country', flat=True).distinct(),
            'active_date_from': date_from, 'active_date_to': date_to,
            'active_path': path, 'active_country': country,
            'has_filters': bool(date_from or date_to or path or country),
            'filtered_count': visits.count(),
            'filtered_unique': visits.values('session_key').distinct().count(),
            'visits_by_country': countries,
            'top_pages': visits.values('page_url').annotate(count=Count('pk')).order_by('-count', 'page_url')[:10],
            'chart_labels': [row['day'].isoformat() for row in chart],
            'chart_data': [row['count'] for row in chart],
            'visits': page.object_list, 'page_obj': page, 'filter_query': query.urlencode(),
        })
        return context


class UserBulkDeleteView(LoginRequiredMixin, UserPassesTestMixin, View):
    def test_func(self):
        return self.request.user.allows('access.delete_users')

    def post(self, request):
        ids = set(request.POST.getlist('user_ids')) - {str(request.user.pk)}
        for target in User.objects.filter(pk__in=ids).exclude(role='admin'):
            if not can_administer(request.user, target):
                messages.error(request, f'{target} : ce compte dispose de droits que vous ne possédez pas.')
                continue
            try:
                target.delete()
            except ProtectedError:
                messages.error(request, f'{target} est lié à un historique : suspendez le compte au lieu de le supprimer.')
        return redirect('dashboard:user_list')


class UserBulkStatusView(LoginRequiredMixin, UserPassesTestMixin, View):
    def test_func(self):
        return self.request.user.allows('access.delete_users')

    def post(self, request):
        is_active = request.POST.get('action') == 'activate'
        ids = set(request.POST.getlist('user_ids')) - {str(request.user.pk)}
        for target in User.objects.filter(pk__in=ids).exclude(role='admin').exclude(is_active=is_active):
            try:
                set_account_active(target, is_active, request.user, 'action groupée')
            except (PermissionDenied, ValidationError) as exc:
                messages.error(request, f"{target} : {' '.join(getattr(exc, 'messages', None) or [str(exc)])}")
        return redirect('dashboard:user_list')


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
    if not cleaned_data.get('create_new_client'):
        return cleaned_data.get('client')

    name = (cleaned_data.get('client_name') or '').strip()
    email = (cleaned_data.get('client_email') or '').strip()
    phone = (cleaned_data.get('client_phone') or '').strip()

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
            return client

    return Client.objects.create(
        name=name,
        email=email,
        phone=phone,
        contact_person=name,
        created_by=user,
    )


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
        return self.request.user.is_authenticated and self.request.user.allows('access.delete_users')

    def handle_no_permission(self):
        messages.error(self.request, "Seuls les administrateurs peuvent effectuer cette action.")
        return redirect('dashboard:user_list')


class RoleRequiredMixin(UserPassesTestMixin):
    permission = None
    permission_denied_message = "Vous n'avez pas l'autorisation d'accéder à cette section."
    permission_redirect = 'dashboard:home'

    def test_func(self):
        return (
            self.request.user.is_authenticated and self.permission is not None
            and self.request.user.allows(self.permission)
        )

    def handle_no_permission(self):
        messages.error(self.request, self.permission_denied_message)
        return redirect(self.permission_redirect)


class CRMAccessMixin(RoleRequiredMixin):
    permission = 'crm.manage_crm'
    permission_denied_message = "Accès réservé aux rôles CRM, pilotage, finance ou marketing."


class ProjectAccessMixin(RoleRequiredMixin):
    permission = 'projects.manage_projects'
    permission_denied_message = "Accès réservé aux responsables projet, à la direction et aux administrateurs."


class ProjectScopeMixin:
    """A project manager only reaches the projects they lead or take part in."""
    writes = False

    def get_queryset(self):
        return (managed_projects if self.writes else visible_projects)(self.request.user)


class FinanceAccessMixin(RoleRequiredMixin):
    permission = 'finance.manage_finance'
    permission_denied_message = "Accès réservé à la finance, à la direction et aux administrateurs."


class ServiceAccessMixin(RoleRequiredMixin):
    permission = 'services.manage_services'
    permission_denied_message = "Accès réservé aux rôles projet, marketing, direction ou administration."


class ContentAccessMixin(RoleRequiredMixin):
    permission = 'content.manage_content'
    permission_denied_message = "Accès réservé au marketing, à la direction et aux administrateurs."


class UserManagementMixin(RoleRequiredMixin):
    permission = 'access.manage_users'
    permission_denied_message = "Accès réservé à la direction et aux administrateurs."


class DashboardHomeView(DashboardAccessMixin, TemplateView):
    """Personal dashboard: widgets the person may see, over the period they choose."""
    template_name = 'dashboard/dashboard.html'

    def get_context_data(self, **kwargs):
        from apps.reporting import widgets
        from apps.reporting.periods import resolve

        user, today = self.request.user, timezone.localdate()
        start, end, form = resolve(self.request.GET, default='month')
        groups, shown, hidden = widgets.build(user, widgets.Period(start, end))
        charts = [{'title': c.title, 'labels': [str(label) for label in c.labels], 'kind': c.kind, 'unit': c.unit,
                   'series': [{'name': name, 'values': [float(v or 0) for v in values]} for name, values in c.series],
                   'rows': [[label, *(values[i] for _name, values in c.series)] for i, label in enumerate(c.labels)],
                   'empty': not any(any(values) for _name, values in c.series), 'url': item.data['url']}
                  for item in groups['chart'] for c in [item.data['chart']]]
        context = super().get_context_data(
            page_title='Tableau de bord', today=today, start=start, end=end, period_form=form, stats=groups['stat'],
            charts=charts, lists=groups['list'], options=[(w, True) for w in shown] + [(w, False) for w in hidden], **kwargs)
        if user.can_manage_content:
            context.update(self.visits(today))
        return context

    @staticmethod
    def visits(today):
        visits = filter_public_visits(Visite.objects.all())
        today_visits = visits.filter(date_visite__date=today)
        month_visits = visits.filter(date_visite__date__gte=today.replace(day=1), date_visite__date__lte=today)
        days = [today - timedelta(days=offset) for offset in range(6, -1, -1)]
        counts = dict(
            visits.filter(date_visite__date__range=(days[0], today)).annotate(day=TruncDate('date_visite')).values('day')
            .annotate(count=Count('pk')).values_list('day', 'count'))
        data = [counts.get(day, 0) for day in days]
        return {
            'visits_today': today_visits.count(),
            'unique_visitors_today': today_visits.values('session_key').distinct().count(),
            'visits_month': month_visits.count(),
            'top_pages': month_visits.values('page_url').annotate(count=Count('pk')).order_by('-count', 'page_url')[:5],
            'top_countries': month_visits.exclude(country='').values('country', 'country_code').annotate(
                count=Count('pk')).order_by('-count', 'country')[:5],
            'visit_chart_data': data,
            'visit_chart': {'title': 'Visites', 'labels': [f'{day:%d/%m}' for day in days], 'kind': 'bar', 'unit': '',
                            'series': [{'name': 'Visites', 'values': data}]},
        }


class DashboardLayoutView(DashboardAccessMixin, View):
    """Save which widgets a person sees and in which order."""

    def post(self, request):
        from apps.reporting.models import DashboardLayout
        from apps.reporting.widgets import available

        if 'reset' in request.POST:
            DashboardLayout.objects.filter(user=request.user).delete()
            messages.success(request, 'Tableau de bord rétabli.')
            return redirect('dashboard:home')
        allowed, on = {w.slug for w in available(request.user)}, set(request.POST.getlist('on'))
        order = [slug for slug in dict.fromkeys(request.POST.getlist('order')) if slug in allowed]
        DashboardLayout.objects.update_or_create(user=request.user, defaults={
            'widgets': [{'slug': slug, 'on': slug in on} for slug in order]})
        messages.success(request, 'Tableau de bord enregistré.')
        return redirect('dashboard:home')


# ========== CLIENTS ==========

class ClientListView(CRMAccessMixin, DashboardAccessMixin, ListView):
    model = Client
    template_name = 'dashboard/clients/list.html'
    context_object_name = 'clients'
    paginate_by = 20
    
    def get_queryset(self):
        queryset = Client.objects.all()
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
        return context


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


class ClientDeleteView(CRMAccessMixin, DashboardAccessMixin, SafeDeleteMixin, DeleteView):
    model = Client
    template_name = 'dashboard/finance/confirm_delete.html'
    success_url = reverse_lazy('dashboard:client_list')
    extra_context = {'page_title': 'Supprimer le client', 'cancel_url': success_url}
    success_message = 'Client supprimé avec succès.'


# ========== PROJECTS ==========

class ProjectListView(ProjectAccessMixin, DashboardAccessMixin, ListView):
    model = Project
    template_name = 'dashboard/projects/list.html'
    context_object_name = 'projects'
    paginate_by = 20
    
    def get_queryset(self):
        queryset = visible_projects(self.request.user).select_related('client', 'service', 'project_manager')
        status = self.request.GET.get('status')
        if status:
            queryset = queryset.filter(status=status)
        return queryset
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['page_title'] = 'Projets'
        return context


class ProjectDetailView(ProjectAccessMixin, DashboardAccessMixin, ProjectScopeMixin, DetailView):
    model = Project
    template_name = 'dashboard/projects/detail.html'
    context_object_name = 'project'
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['page_title'] = self.object.name
        context['milestones'] = self.object.milestones.all()
        context['documents'] = self.object.documents.all()
        if self.request.user.can_manage_finance:
            context['project_invoices'] = self.object.invoices.all()
            context['project_payments'] = Payment.objects.filter(invoice__project=self.object).select_related('invoice')
            context['project_expenses'] = self.object.expenses.all()
        return context


class ProjectCreateView(ProjectAccessMixin, DashboardAccessMixin, CreateView):
    model = Project
    form_class = ProjectForm
    template_name = 'dashboard/projects/form.html'
    success_url = reverse_lazy('dashboard:project_list')
    
    def form_valid(self, form):
        form.instance.project_manager = form.instance.project_manager or self.request.user
        messages.success(self.request, 'Projet créé avec succès.')
        return super().form_valid(form)
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['page_title'] = 'Nouveau Projet'
        context['action'] = 'create'
        return context


class ProjectUpdateView(ProjectAccessMixin, DashboardAccessMixin, ProjectScopeMixin, UpdateView):
    writes = True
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


class ProjectDeleteView(ProjectAccessMixin, DashboardAccessMixin, ProjectScopeMixin, SafeDeleteMixin, DeleteView):
    writes = True
    model = Project
    template_name = 'dashboard/finance/confirm_delete.html'
    success_url = reverse_lazy('dashboard:project_list')
    extra_context = {'page_title': 'Supprimer le projet', 'cancel_url': success_url}
    success_message = 'Projet supprimé avec succès.'


class ProjectPortfolioLinkView(ProjectAccessMixin, DashboardAccessMixin, View):
    def dispatch(self, request, *args, **kwargs):
        if request.user.is_authenticated and not request.user.can_manage_content:
            messages.error(request, "L'accès au contenu est requis pour lier un projet au portfolio.")
            return redirect('dashboard:home')
        return super().dispatch(request, *args, **kwargs)

    def get(self, request, pk):
        project = get_object_or_404(managed_projects(self.request.user), pk=pk)
        if hasattr(project, 'portfolio_entry'):
            return redirect('dashboard:portfolio_update', pk=project.portfolio_entry.pk)
        return render(request, 'dashboard/content/link_existing.html', {
            'page_title': 'Lier un projet au portfolio',
            'source': project,
            'entries': PortfolioProject.objects.filter(project__isnull=True),
            'create_url': reverse_lazy('dashboard:project_portfolio_create', kwargs={'pk': pk}),
        })

    def post(self, request, pk):
        project = get_object_or_404(managed_projects(self.request.user), pk=pk)
        if hasattr(project, 'portfolio_entry'):
            return redirect('dashboard:portfolio_update', pk=project.portfolio_entry.pk)
        entry_id = request.POST.get('entry', '')
        if not entry_id.isdecimal():
            messages.error(request, "Sélectionnez une réalisation valide.")
            return redirect('dashboard:project_portfolio_link', pk=pk)
        entry = get_object_or_404(PortfolioProject, pk=entry_id, project__isnull=True)
        with transaction.atomic():
            Project.objects.select_for_update().get(pk=pk)
            if PortfolioProject.objects.filter(project=project).exists():
                messages.error(request, "Ce projet possède déjà une réalisation liée.")
                return redirect('dashboard:project_detail', pk=pk)
            if not PortfolioProject.objects.filter(pk=entry.pk, project__isnull=True).update(project=project):
                messages.error(request, "Cette réalisation a déjà été liée à un autre projet.")
                return redirect('dashboard:project_portfolio_link', pk=pk)
        messages.success(request, "Réalisation existante liée au projet, sans modifier sa publication.")
        return redirect('dashboard:portfolio_update', pk=entry.pk)


class ProjectPortfolioCreateView(ProjectAccessMixin, DashboardAccessMixin, CreateView):
    model = PortfolioProject
    form_class = PortfolioProjectForm
    template_name = 'dashboard/content/portfolio_form.html'

    def dispatch(self, request, *args, **kwargs):
        if request.user.is_authenticated and not request.user.can_manage_content:
            messages.error(request, "L'accès au contenu est requis pour créer une réalisation.")
            return redirect('dashboard:home')
        if self.test_func():      # otherwise dispatch() refuses, without saying whether the record exists
            self.project = get_object_or_404(managed_projects(self.request.user), pk=kwargs['pk'])
        return super().dispatch(request, *args, **kwargs)

    def get_initial(self):
        return {
            'title': self.project.name, 'description': self.project.description,
            'client_name': self.project.client.name, 'service': self.project.service,
            'year': (self.project.completion_date or self.project.start_date).year,
            'category': 'other',
        }

    def get_form(self, form_class=None):
        form = super().get_form(form_class)
        form.fields.pop('is_active')
        return form

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['page_title'] = 'Créer un brouillon portfolio'
        return context

    def form_valid(self, form):
        with transaction.atomic():
            Project.objects.select_for_update().get(pk=self.project.pk)
            if PortfolioProject.objects.filter(project=self.project).exists():
                form.add_error(None, "Ce projet possède déjà une réalisation liée.")
                return self.form_invalid(form)
            form.instance.project = self.project
            form.instance.is_active = False
            self.object = form.save()
        messages.success(self.request, "Brouillon créé. Vérifiez le contenu avant de l'activer.")
        return redirect('dashboard:portfolio_update', pk=self.object.pk)


class ClientPartnerLinkView(CRMAccessMixin, DashboardAccessMixin, View):
    def dispatch(self, request, *args, **kwargs):
        if request.user.is_authenticated and not request.user.can_manage_content:
            messages.error(request, "L'accès au contenu est requis pour lier un partenaire.")
            return redirect('dashboard:home')
        return super().dispatch(request, *args, **kwargs)

    def get(self, request, pk):
        client = get_object_or_404(Client, pk=pk)
        if hasattr(client, 'partner_record'):
            return redirect('dashboard:partner_update', pk=client.partner_record.pk)
        return render(request, 'dashboard/content/link_existing.html', {
            'page_title': 'Lier un client à un partenaire',
            'source': client, 'entries': Partner.objects.filter(client__isnull=True),
            'create_url': reverse_lazy('dashboard:client_partner_create', kwargs={'pk': pk}),
        })

    def post(self, request, pk):
        client = get_object_or_404(Client, pk=pk)
        if hasattr(client, 'partner_record'):
            return redirect('dashboard:partner_update', pk=client.partner_record.pk)
        entry_id = request.POST.get('entry', '')
        if not entry_id.isdecimal():
            messages.error(request, "Sélectionnez un partenaire valide.")
            return redirect('dashboard:client_partner_link', pk=pk)
        partner = get_object_or_404(Partner, pk=entry_id, client__isnull=True)
        with transaction.atomic():
            Client.objects.select_for_update().get(pk=pk)
            if Partner.objects.filter(client=client).exists():
                messages.error(request, "Ce client possède déjà un partenaire lié.")
                return redirect('dashboard:client_detail', pk=pk)
            if not Partner.objects.filter(pk=partner.pk, client__isnull=True).update(client=client):
                messages.error(request, "Ce partenaire est déjà lié à un autre client.")
                return redirect('dashboard:client_partner_link', pk=pk)
        messages.success(request, "Partenaire existant lié au client.")
        return redirect('dashboard:partner_update', pk=partner.pk)


class ClientPartnerCreateView(CRMAccessMixin, DashboardAccessMixin, CreateView):
    model = Partner
    form_class = PartnerForm
    template_name = 'dashboard/partners/form.html'

    def dispatch(self, request, *args, **kwargs):
        if request.user.is_authenticated and not request.user.can_manage_content:
            messages.error(request, "L'accès au contenu est requis pour créer un partenaire.")
            return redirect('dashboard:home')
        if self.test_func():      # otherwise dispatch() refuses, without saying whether the record exists
            self.client_record = get_object_or_404(Client, pk=kwargs['pk'])
        return super().dispatch(request, *args, **kwargs)

    def get_initial(self):
        return {'name': self.client_record.name, 'website_url': self.client_record.website}

    def get_form(self, form_class=None):
        form = super().get_form(form_class)
        form.fields.pop('is_featured')
        return form

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['page_title'] = 'Créer un partenaire lié'
        return context

    def form_valid(self, form):
        with transaction.atomic():
            Client.objects.select_for_update().get(pk=self.client_record.pk)
            if Partner.objects.filter(client=self.client_record).exists():
                form.add_error(None, "Ce client possède déjà un partenaire lié.")
                return self.form_invalid(form)
            form.instance.client = self.client_record
            form.instance.is_featured = False
            self.object = form.save()
        messages.success(self.request, "Partenaire créé et lié au client ; il n'est pas encore affiché sur le site.")
        return redirect('dashboard:partner_update', pk=self.object.pk)


# ========== FINANCE ==========

class FinanceOverviewView(FinanceAccessMixin, DashboardAccessMixin, TemplateView):
    template_name = 'dashboard/finance/overview.html'
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['page_title'] = 'Finance'
        
        # Résumé financier
        totals = InvoiceService.financial_totals()
        context['total_revenue'] = totals['revenue']
        context['total_expenses'] = totals['expenses']
        context['net_profit'] = totals['net_profit']
        revenue = totals['revenue']
        context['profit_margin'] = (totals['net_profit'] / revenue * 100) if revenue else Decimal('0')

        # Factures en attente
        context['pending_invoices'] = Invoice.objects.filter(
            status__in=[InvoiceStatus.SENT, InvoiceStatus.PARTIALLY_PAID, InvoiceStatus.OVERDUE]
        ).prefetch_related('line_items', 'payments')
        context['pending_amount'] = sum((invoice.outstanding_amount for invoice in context['pending_invoices']), Decimal('0'))
        context['overdue_invoices'] = Invoice.objects.filter(
            due_date__lt=timezone.localdate(),
            status__in=[InvoiceStatus.SENT, InvoiceStatus.PARTIALLY_PAID, InvoiceStatus.OVERDUE],
        ).prefetch_related('line_items', 'payments')
        context['overdue_amount'] = sum((invoice.outstanding_amount for invoice in context['overdue_invoices']), Decimal('0'))
        context['invoice_stats'] = {}
        for key, statuses in {
            'draft': [InvoiceStatus.DRAFT],
            'sent': [InvoiceStatus.SENT, InvoiceStatus.PARTIALLY_PAID, InvoiceStatus.OVERDUE],
            'paid': [InvoiceStatus.PAID],
            'canceled': [InvoiceStatus.CANCELLED],
        }.items():
            invoices = Invoice.objects.filter(status__in=statuses).prefetch_related('line_items')
            context['invoice_stats'][key] = {
                'count': invoices.count(),
                'amount': sum((invoice.total_amount for invoice in invoices), Decimal('0')),
            }

        external = ExternalTransaction.objects.exclude(status='cancelled')
        open_external = external.filter(status__in=('pending', 'partial'))
        context['debt_amount'] = sum(
            (tx.outstanding_amount for tx in open_external.filter(transaction_type='expense')),
            Decimal('0'),
        )
        context['external_receivable_amount'] = sum(
            (tx.outstanding_amount for tx in open_external.filter(transaction_type='income', category='receivable')),
            Decimal('0'),
        )
        context['subscription_amount'] = sum(
            (tx.outstanding_amount for tx in open_external.filter(category='subscription')),
            Decimal('0'),
        )
        context['supplier_debt_amount'] = sum(
            (tx.outstanding_amount for tx in open_external.filter(category='supplier_invoice')),
            Decimal('0'),
        )
        context['overdue_external_payments'] = open_external.filter(
            transaction_type='expense', due_date__lt=timezone.localdate(),
        )
        context['overdue_external_receivables'] = open_external.filter(
            transaction_type='income', due_date__lt=timezone.localdate(),
        )
        context['expired_proformas'] = Proforma.objects.filter(
            expiry_date__lt=timezone.localdate(),
            status__in=['sent', 'draft'],
        )

        context['expense_by_category'] = [
            {'label': label, 'total': Expense.objects.filter(category=value).aggregate(total=Sum('amount'))['total'] or 0}
            for value, label in Expense.EXPENSE_CATEGORY
        ]
        external_expenses = external.filter(
            transaction_type='expense', category__in=EXPENSE_TRANSACTION_CATEGORIES
        ).values('category').annotate(total=Sum('amount')).order_by('category')
        category_labels = dict(ExternalTransaction.CATEGORY_CHOICES)
        context['expense_by_category'].extend(
            {'label': f"{category_labels[row['category']]} (transaction)", 'total': row['total']}
            for row in external_expenses
        )
        context['monthly_data'] = []
        current_month = timezone.localdate().replace(day=1)
        for month_offset in range(5, -1, -1):
            month_index = current_month.year * 12 + current_month.month - 1 - month_offset
            month_year, month_number = divmod(month_index, 12)
            month = current_month.replace(year=month_year, month=month_number + 1)
            next_month_index = month_index + 1
            next_month_year, next_month_number = divmod(next_month_index, 12)
            next_month = month.replace(year=next_month_year, month=next_month_number + 1)
            month_totals = InvoiceService.financial_totals(month, next_month - timedelta(days=1))
            context['monthly_data'].append({
                'label': month.strftime('%b %Y'),
                'revenue': month_totals['revenue'],
                'expense': month_totals['expenses'],
            })
        
        # Derniers paiements
        context['recent_payments'] = Payment.objects.order_by('-payment_date')[:10]
        
        # Dernières dépenses
        context['recent_expenses'] = Expense.objects.order_by('-expense_date')[:10]
        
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
        context['stats'], context['revenue'] = InvoiceService.invoice_list_statistics()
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
        context = self.get_context_data(form=form)
        formset = context['formset']

        if not formset.is_valid():
            return self.render_to_response(self.get_context_data(form=form, formset=formset))

        form.instance.client = _create_or_select_client(form.cleaned_data, self.request.user)
        form.instance.created_by = self.request.user

        with transaction.atomic():
            self.object = form.save()
            formset.instance = self.object
            formset.save()
            _sync_document_amount(self.object)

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
        from apps.core.status import InvoiceStatus
        
        if new_status in [status[0] for status in InvoiceStatus.choices]:
            invoice.status = new_status
            invoice.save()
            messages.success(request, f'Statut de la facture {invoice.invoice_number} changé en {invoice.get_status_display()}.')
        else:
            messages.error(request, 'Statut invalide.')
        
        return redirect('dashboard:invoice_detail', pk=invoice.pk)


class InvoicePDFView(FinanceAccessMixin, DashboardAccessMixin, View):
    """Génération PDF professionnelle de facture"""
    def get(self, request, pk):
        invoice = get_object_or_404(Invoice, pk=pk)
        html_string = render_to_string('finance/invoice_pdf.html', {'document': invoice})
        
        # Try to use WeasyPrint if available, otherwise return HTML for browser printing
        try:
            from weasyprint import HTML
            pdf_bytes = HTML(string=html_string, base_url=request.build_absolute_uri('/')).write_pdf()
            response = HttpResponse(pdf_bytes, content_type='application/pdf')
            response['Content-Disposition'] = f'attachment; filename="facture-{invoice.invoice_number}.pdf"'
            return response
        except ImportError:
            # Fallback: return HTML with print stylesheet
            response = HttpResponse(html_string, content_type='text/html; charset=utf-8')
            return response
        except AttributeError as exc:
            if 'pango_context_set_round_glyph_positions' not in str(exc):
                raise
            logger.warning('Rendu PDF indisponible : version de Pango incompatible (%s).', exc)
            html_string = render_to_string('finance/invoice_pdf.html', {'document': invoice, 'pdf_unavailable': True})
            return HttpResponse(html_string, content_type='text/html; charset=utf-8')


class InvoiceSendView(FinanceAccessMixin, DashboardAccessMixin, View):
    def post(self, request, pk):
        invoice = get_object_or_404(Invoice, pk=pk)
        success, message = InvoiceService.send_invoice_to_client(invoice, send_pdf=True)
        if success:
            messages.success(request, message)
        else:
            messages.error(request, message)
        return redirect('dashboard:invoice_detail', pk=invoice.pk)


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
        context = self.get_context_data(form=form)
        formset = context['formset']
        if not formset.is_valid():
            return self.render_to_response(self.get_context_data(form=form, formset=formset))

        form.instance.client = _create_or_select_client(form.cleaned_data, self.request.user)
        form.instance.created_by = self.request.user

        with transaction.atomic():
            self.object = form.save()
            formset.instance = self.object
            formset.save()
            _sync_document_amount(self.object)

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
        from apps.core.status import InvoiceStatus
        
        if new_status in [status[0] for status in InvoiceStatus.choices]:
            proforma.status = new_status
            proforma.save()
            messages.success(request, f'Statut du proforma {proforma.proforma_number} changé en {proforma.get_status_display()}.')
        else:
            messages.error(request, 'Statut invalide.')
        
        return redirect('dashboard:proforma_detail', pk=proforma.pk)


class ProformaPDFView(FinanceAccessMixin, DashboardAccessMixin, View):
    """Génération PDF professionnelle de proforma"""
    def get(self, request, pk):
        proforma = get_object_or_404(Proforma, pk=pk)
        html_string = render_to_string('finance/proforma_pdf.html', {'document': proforma})
        
        # Try to use WeasyPrint if available, otherwise return HTML for browser printing
        try:
            from weasyprint import HTML
            pdf_bytes = HTML(string=html_string, base_url=request.build_absolute_uri('/')).write_pdf()
            response = HttpResponse(pdf_bytes, content_type='application/pdf')
            response['Content-Disposition'] = f'attachment; filename="proforma-{proforma.proforma_number}.pdf"'
            return response
        except ImportError:
            # Fallback: return HTML with print stylesheet
            response = HttpResponse(html_string, content_type='text/html; charset=utf-8')
            return response
        except AttributeError as exc:
            if 'pango_context_set_round_glyph_positions' not in str(exc):
                raise
            logger.warning('Rendu PDF indisponible : version de Pango incompatible (%s).', exc)
            html_string = render_to_string('finance/proforma_pdf.html', {'document': proforma, 'pdf_unavailable': True})
            return HttpResponse(html_string, content_type='text/html; charset=utf-8')


class ProformaSendView(FinanceAccessMixin, DashboardAccessMixin, View):
    """Send proforma by email to client"""
    def post(self, request, pk):
        proforma = get_object_or_404(Proforma, pk=pk)
        
        try:
            from apps.core.notifications import send_email_with_template
            from django.utils import timezone
            
            # Prepare email context
            context = {
                'proforma': proforma,
                'client': proforma.client,
                'company': {
                    'name': 'Code Growth Alive',
                    'address': 'Kinshasa, Democratic Republic of Congo',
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
                    f'✅ Proforma {proforma.proforma_number} converti en facture {invoice.invoice_number}'
                )
        except Exception as e:
            messages.error(request, f'❌ Erreur lors de la conversion: {str(e)}')
        
        return redirect('dashboard:proforma_detail', pk=proforma.pk)


class PaymentListView(FinanceAccessMixin, DashboardAccessMixin, ListView):
    model = Payment
    template_name = 'dashboard/finance/payment_list.html'
    context_object_name = 'payments'
    paginate_by = 20
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['page_title'] = 'Paiements'
        context['payment_methods'] = Payment.PAYMENT_METHOD
        return context


class PaymentDetailView(FinanceAccessMixin, DashboardAccessMixin, DetailView):
    model = Payment
    template_name = 'dashboard/finance/payment_detail.html'
    context_object_name = 'payment'


class PaymentUpdateView(FinanceAccessMixin, DashboardAccessMixin, UpdateView):
    model = Payment
    form_class = PaymentForm
    template_name = 'dashboard/finance/payment_form.html'
    success_url = reverse_lazy('dashboard:payment_list')

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['page_title'] = 'Modifier le paiement'
        return context

    def form_valid(self, form):
        previous_invoice_id = self.get_object().invoice_id
        with transaction.atomic():
            response = super().form_valid(form)
            if previous_invoice_id != self.object.invoice_id and previous_invoice_id:
                Payment.sync_status_for_invoice(previous_invoice_id)
        messages.success(self.request, 'Paiement mis à jour avec succès.')
        return response


class PaymentDeleteView(FinanceAccessMixin, DashboardAccessMixin, DeleteView):
    model = Payment
    template_name = 'dashboard/finance/confirm_delete.html'
    success_url = reverse_lazy('dashboard:payment_list')

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['cancel_url'] = self.success_url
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


class ExpenseListView(FinanceAccessMixin, DashboardAccessMixin, ListView):
    model = Expense
    template_name = 'dashboard/finance/expense_list.html'
    context_object_name = 'expenses'
    paginate_by = 20
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['page_title'] = 'Dépenses'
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


class ExpenseUpdateView(FinanceAccessMixin, DashboardAccessMixin, UpdateView):
    model = Expense
    form_class = ExpenseForm
    template_name = 'dashboard/finance/expense_form.html'
    success_url = reverse_lazy('dashboard:expense_list')

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['page_title'] = 'Modifier la dépense'
        return context


class ExpenseDeleteView(FinanceAccessMixin, DashboardAccessMixin, DeleteView):
    model = Expense
    template_name = 'dashboard/finance/confirm_delete.html'
    success_url = reverse_lazy('dashboard:expense_list')

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['cancel_url'] = self.success_url
        return context
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['page_title'] = 'Nouvelle Dépense'
        return context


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
        month_end = (month_start + timedelta(days=32)).replace(day=1) - timedelta(days=1)
        totals = InvoiceService.financial_totals(month_start, month_end)
        total_revenue = totals['revenue']
        total_expenses = totals['expenses']
        report, created = FinancialReport.objects.update_or_create(
            month=month_start,
            defaults={
                'total_revenue': total_revenue,
                'total_expenses': total_expenses,
                'net_profit': total_revenue - total_expenses,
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
        context['page_title'] = 'Historique des rapports équipe'
        context['active_kind'] = kind
        context['daily_count'] = TeamReportHistory.objects.filter(report_type='daily').count()
        context['weekly_count'] = TeamReportHistory.objects.filter(report_type='weekly').count()
        context['pending_reviews'] = TeamReportHistory.objects.filter(report_type='weekly', reviewed_at__isnull=True).count()
        return context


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

class ServiceListView(ServiceAccessMixin, DashboardAccessMixin, ListView):
    model = Service
    template_name = 'dashboard/services/list.html'
    context_object_name = 'services'
    paginate_by = 20
    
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


# ========== CONTACTS & QUOTES ==========

class DeleteRecordView(DashboardAccessMixin, View):
    """Delete one record on POST, then go back to its list. The page asks for confirmation."""
    http_method_names = ['post']
    model = None
    success_url = None
    success_message = ''

    def post(self, request, pk):
        get_object_or_404(self.model, pk=pk).delete()
        messages.success(request, self.success_message)
        return redirect(self.success_url)


def apply_follow_up(request, record):
    """Status, priority and assignee sent from a contact or quote page. Unknown values are refused."""
    for field, label in (('status', 'Statut'), ('priority', 'Priorité')):
        if field in request.POST and hasattr(record, field):
            if request.POST[field] in dict(record._meta.get_field(field).choices):
                setattr(record, field, request.POST[field])
            else:
                messages.error(request, f'{label} inconnu.')
    if 'assigned_to' in request.POST:
        chosen = request.POST['assigned_to']
        member = User.objects.filter(is_staff=True, pk=chosen).first() if chosen.isdigit() else None
        if chosen and member is None:
            messages.error(request, 'Collaborateur inconnu.')
        else:
            record.assigned_to = member


class ContactDeleteView(CRMAccessMixin, DeleteRecordView):
    model = Contact
    success_url = 'dashboard:contact_list'
    success_message = 'Message supprimé.'


class QuoteDeleteView(CRMAccessMixin, DeleteRecordView):
    model = Quote
    success_url = 'dashboard:quote_list'
    success_message = 'Demande de devis supprimée.'


class ContactBulkView(CRMAccessMixin, DashboardAccessMixin, View):
    http_method_names = ['post']

    def post(self, request):
        ids = [pk for pk in request.POST.getlist('selected_ids') if pk.isdigit()]
        if ids:
            self.apply(request, Contact.objects.filter(pk__in=ids))
        else:
            messages.warning(request, 'Aucun message sélectionné.')
        return redirect('dashboard:contact_list')


class ContactBulkStatusView(ContactBulkView):
    def apply(self, request, contacts):
        status = request.POST.get('new_status')
        if status not in dict(Contact.STATUS_CHOICES):
            messages.error(request, 'Choisissez un statut.')
            return
        messages.success(request, f'{contacts.update(status=status)} message(s) mis à jour.')


class ContactBulkDeleteView(ContactBulkView):
    def apply(self, request, contacts):
        count = contacts.count()
        contacts.delete()
        messages.success(request, f'{count} message(s) supprimé(s).')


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
        
        apply_follow_up(request, contact)
        if 'notes' in request.POST:
            contact.notes = request.POST['notes']
        contact.save()
        messages.success(request, 'Message mis à jour.')
        return redirect('dashboard:contact_detail', pk=pk)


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

        if status in dict(NewsletterSubscription.STATUS_CHOICES):
            queryset = queryset.filter(status=status)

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


class NewsletterSubscriberExportView(ContentAccessMixin, DashboardAccessMixin, View):
    def get(self, request):
        response = HttpResponse(content_type='text/csv; charset=utf-8')
        response['Content-Disposition'] = 'attachment; filename="newsletter-subscribers.csv"'
        writer = csv.writer(response)
        writer.writerow(['Email', 'Nom', 'Téléphone', 'Source', 'Statut', 'Date'])
        for subscriber in NewsletterSubscription.objects.order_by('-subscribed_at').iterator():
            values = [subscriber.email, subscriber.name, subscriber.phone,
                      subscriber.get_source_display(), subscriber.get_status_display(),
                      subscriber.subscribed_at.isoformat()]
            writer.writerow([
                "'" + value if value.startswith(('\t', '\r', '\n')) or value.lstrip().startswith(('=', '+', '-', '@')) else value
                for value in values
            ])
        return response


class NewsletterSubscriberDeleteView(ContentAccessMixin, DashboardAccessMixin, DeleteView):
    model = NewsletterSubscription
    success_url = reverse_lazy('dashboard:newsletter_subscribers')
    http_method_names = ['post']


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
        context['uses_console_email_backend'] = not email_backend_can_send()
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
        messages.success(self.request, '✅ Newsletter créée avec succès!')
        return redirect(self.get_success_url())
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['page_title'] = 'Créer une Newsletter'
        context['active_subscribers'] = NewsletterSubscription.objects.filter(status='active').count()
        context['uses_console_email_backend'] = not email_backend_can_send()
        return context
    
    def get_success_url(self):
        return reverse_lazy('dashboard:newsletter_detail', kwargs={'pk': self.object.pk})


class NewsletterEditView(ContentAccessMixin, DashboardAccessMixin, UpdateView):
    """Éditer une newsletter (seulement si brouillon)"""
    model = Newsletter
    form_class = NewsletterForm
    template_name = 'dashboard/newsletter/newsletter_form.html'
    
    def get_queryset(self):
        # Empêcher la modification des newsletters envoyées
        return Newsletter.objects.filter(status__in=['draft', 'failed', 'scheduled']).exclude(logs__status='success')
    
    def form_valid(self, form):
        scheduled_at = form.cleaned_data['scheduled_at']
        updated = Newsletter.objects.filter(pk=self.object.pk, status=self.object.status).exclude(
            logs__status='success'
        ).update(
            title=form.cleaned_data['title'],
            subject=form.cleaned_data['subject'],
            content_html=form.cleaned_data['content_html'],
            scheduled_at=scheduled_at,
            status='scheduled' if scheduled_at else 'draft',
            recipient_count=NewsletterSubscription.objects.filter(status='active').count(),
            updated_at=timezone.now(),
        )
        if not updated:
            messages.error(self.request, "La newsletter a changé pendant la modification. Veuillez réessayer.")
            return redirect('dashboard:newsletter_detail', pk=self.object.pk)
        messages.success(self.request, '✅ Newsletter mise à jour!')
        return redirect(self.get_success_url())
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['page_title'] = f'Éditer: {self.object.title}'
        context['active_subscribers'] = NewsletterSubscription.objects.filter(status='active').count()
        context['uses_console_email_backend'] = not email_backend_can_send()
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
        context['can_edit'] = self.object.status in ('draft', 'failed', 'scheduled') and not context['success_logs']
        context['uses_console_email_backend'] = not email_backend_can_send()
        return context


class NewsletterSendView(ContentAccessMixin, DashboardAccessMixin, View):
    """Action pour envoyer une newsletter"""
    
    def post(self, request, pk):
        from apps.core.notifications import send_newsletter_to_subscribers
        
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
            if newsletter.status == 'sent':
                messages.success(request, f'✅ Newsletter envoyée : {sent_count} email(s) livré(s) au backend.')
            else:
                messages.error(request, f"❌ Envoi incomplet : {sent_count} réussi(s), {newsletter.failed_count} échec(s).")
        except Exception as e:
            messages.error(request, f'❌ Erreur lors de l\'envoi: {str(e)}')
        
        return redirect('dashboard:newsletter_detail', pk=pk)


class NewsletterDeleteView(ContentAccessMixin, DashboardAccessMixin, DeleteView):
    """Supprimer une newsletter"""
    model = Newsletter
    template_name = 'dashboard/newsletter/newsletter_confirm_delete.html'
    
    def get_queryset(self):
        # Empêcher la suppression des newsletters envoyées
        return Newsletter.objects.filter(status__in=['draft', 'failed', 'scheduled'])
    
    def delete(self, request, *args, **kwargs):
        messages.success(request, '✅ Newsletter supprimée!')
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
        
        apply_follow_up(request, quote)
        price = request.POST.get('estimated_price', '').strip().replace(',', '.')
        if 'estimated_price' in request.POST:
            try:
                quote.estimated_price = quote._meta.get_field('estimated_price').clean(price or None, quote)
            except ValidationError:
                quote.estimated_price = Quote.objects.values_list('estimated_price', flat=True).get(pk=pk)
                messages.error(request, 'Prix invalide.')
        quote.save()
        messages.success(request, 'Demande mise à jour.')
        return redirect('dashboard:quote_detail', pk=pk)


# ========== NOTIFICATIONS ==========

class NotificationListView(DashboardAccessMixin, ListView):
    model = Notification
    template_name = 'dashboard/notifications.html'
    context_object_name = 'notifications'
    paginate_by = 50
    
    def get_queryset(self):
        queryset = Notification.objects.filter(user=self.request.user)
        status = self.request.GET.get('status', 'all')
        if status in ('read', 'unread'):
            queryset = queryset.filter(is_read=status == 'read')
        return queryset
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['page_title'] = 'Notifications'
        context['active_status'] = self.request.GET.get('status', 'all')
        context['unread_count'] = Notification.objects.filter(user=self.request.user, is_read=False).count()
        return context


class NotificationCreateView(UserManagementMixin, DashboardAccessMixin, FormView):
    template_name = 'dashboard/notification_form.html'
    form_class = ManualNotificationForm
    success_url = reverse_lazy('dashboard:notifications')

    def form_valid(self, form):
        data = form.cleaned_data
        recipients = User.objects.filter(is_active=True).filter(
            Q(role__in=data['roles']) | Q(pk__in=data['users'].values_list('pk', flat=True))
        ).distinct()
        recipients = list(recipients)
        if not recipients:
            form.add_error(None, 'Aucun destinataire actif ne correspond à la sélection.')
            return self.form_invalid(form)
        with transaction.atomic():
            Notification.objects.bulk_create([
                Notification(
                    user=user, title=data['title'], message=data['message'],
                    notification_type=data['notification_type'], link=data['link'],
                )
                for user in recipients
            ])
        messages.success(self.request, f'{len(recipients)} notification(s) créée(s).')
        if data['send_email']:
            from apps.core.notifications.email import email_backend_can_send, send_email_with_template
            from smtplib import SMTPException

            addresses = list(dict.fromkeys(user.email for user in recipients if user.email))
            if not addresses:
                messages.warning(self.request, "Aucun destinataire n'a d'adresse email.")
            elif not email_backend_can_send():
                messages.warning(self.request, "Notifications enregistrées, mais l'envoi email n'est pas configuré.")
            else:
                try:
                    for address in addresses:
                        sent = send_email_with_template(
                            data['title'], [address],
                            html_message=format_html('<p>{}</p>', data['message']),
                            fail_silently=False,
                        )
                        if sent != 1:
                            logger.warning('La notification email à %s n’a pas été envoyée', address)
                            messages.warning(self.request, "Notifications enregistrées, mais certains emails n'ont pas été envoyés.")
                except (SMTPException, OSError):
                    logger.exception('Échec de l’envoi des notifications par email')
                    messages.warning(self.request, "Notifications enregistrées, mais l'envoi email a échoué.")
        return super().form_valid(form)


class MarkAllNotificationsReadView(DashboardAccessMixin, View):
    def post(self, request):
        Notification.objects.filter(user=request.user, is_read=False).update(is_read=True)
        return redirect('dashboard:notifications')


class NotificationBulkMarkReadView(DashboardAccessMixin, BaseNotificationBulkMarkReadView):
    pass


class NotificationBulkDeleteView(DashboardAccessMixin, BaseNotificationBulkDeleteView):
    pass


class MarkNotificationReadView(DashboardAccessMixin, View):
    def post(self, request, pk):
        notification = get_object_or_404(Notification, pk=pk, user=request.user)
        notification.is_read = True
        notification.save()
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
    
    def get_object(self, queryset=None):
        """Récupère ou crée l'instance de paramètres"""
        return SiteSettings.get_settings()
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['page_title'] = 'Paramètres du Site'
        return context
    
    def form_valid(self, form):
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


class TestimonialListView(ContentAccessMixin, DashboardAccessMixin, ListView):
    model = Testimonial
    template_name = 'dashboard/content/testimonial_list.html'
    context_object_name = 'testimonials'
    paginate_by = 20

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


class TeamMemberListView(ContentAccessMixin, DashboardAccessMixin, ListView):
    model = TeamMember
    template_name = 'dashboard/content/team_list.html'
    context_object_name = 'members'
    paginate_by = 20

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['page_title'] = 'Équipe'
        return context


class TeamMemberCreateView(ContentAccessMixin, DashboardAccessMixin, CreateView):
    model = TeamMember
    form_class = TeamMemberForm
    template_name = 'dashboard/content/team_form.html'
    success_url = reverse_lazy('dashboard:team_list')

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['page_title'] = 'Nouveau Membre'
        return context

    def form_valid(self, form):
        messages.success(self.request, 'Membre ajouté avec succès.')
        return super().form_valid(form)


class TeamMemberUpdateView(ContentAccessMixin, DashboardAccessMixin, UpdateView):
    model = TeamMember
    form_class = TeamMemberForm
    template_name = 'dashboard/content/team_form.html'
    success_url = reverse_lazy('dashboard:team_list')

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['page_title'] = 'Modifier Membre'
        return context


class TeamMemberDeleteView(ContentAccessMixin, DashboardAccessMixin, DeleteView):
    model = TeamMember
    template_name = 'dashboard/content/team_confirm_delete.html'
    success_url = reverse_lazy('dashboard:team_list')


class TechnologyListView(ContentAccessMixin, DashboardAccessMixin, ListView):
    model = Technology
    template_name = 'dashboard/content/technology_list.html'
    context_object_name = 'technologies'
    paginate_by = 30

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['page_title'] = 'Technologies'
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


class TechnologyDetailView(ContentAccessMixin, DashboardAccessMixin, DetailView):
    model = Technology
    template_name = 'dashboard/content/technology_detail.html'
    context_object_name = 'technology'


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


class PortfolioProjectListView(ContentAccessMixin, DashboardAccessMixin, ListView):
    model = PortfolioProject
    template_name = 'dashboard/content/portfolio_list.html'
    context_object_name = 'portfolio_projects'
    paginate_by = 20

    def get_queryset(self):
        queryset = PortfolioProject.objects.select_related('service').prefetch_related('technologies', 'team_members')
        search = self.request.GET.get('search', '').strip()
        category = self.request.GET.get('category', '')
        if search:
            queryset = queryset.filter(Q(title__icontains=search) | Q(description__icontains=search))
        if category:
            queryset = queryset.filter(category=category)
        return queryset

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

    def form_valid(self, form):
        if self.request.POST.get('publish') == '1':
            form.instance.is_active = True
        return super().form_valid(form)


class PortfolioProjectDeleteView(ContentAccessMixin, DashboardAccessMixin, DeleteView):
    model = PortfolioProject
    template_name = 'dashboard/content/portfolio_confirm_delete.html'
    success_url = reverse_lazy('dashboard:portfolio_list')


class LegalPageListView(ContentAccessMixin, DashboardAccessMixin, ListView):
    model = LegalPage
    template_name = 'dashboard/content/legal_list.html'
    context_object_name = 'legal_pages'
    paginate_by = 20

    def get_queryset(self):
        queryset = super().get_queryset()
        search = self.request.GET.get('search', '').strip()
        page_type = self.request.GET.get('page_type', '')
        if search:
            queryset = queryset.filter(Q(title__icontains=search) | Q(content__icontains=search))
        if page_type:
            queryset = queryset.filter(page_type=page_type)
        return queryset

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['page_title'] = 'Pages Légales'
        context['page_types'] = LegalPage.PAGE_TYPE_CHOICES
        return context


class LegalPageDetailView(ContentAccessMixin, DashboardAccessMixin, DetailView):
    model = LegalPage
    template_name = 'dashboard/content/legal_detail.html'
    context_object_name = 'legal_page'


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
    fields = ['first_name', 'last_name', 'email', 'phone', 'avatar']
    success_url = reverse_lazy('dashboard:profile')
    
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
        search = self.request.GET.get('search')
        role = self.request.GET.get('role')
        status = self.request.GET.get('status')
        
        if search:
            queryset = queryset.filter(
                Q(username__icontains=search) | 
                Q(email__icontains=search) |
                Q(first_name__icontains=search) |
                Q(last_name__icontains=search)
            )
        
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
        context['can_delete_users'] = self.request.user.allows('access.delete_users')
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
        context['can_delete_user'] = self.request.user.allows('access.delete_users') and self.request.user.pk != self.object.pk
        return context


class UserCreateView(UserManagementMixin, DashboardAccessMixin, CreateView):
    """Création d'un nouvel utilisateur"""
    model = User
    form_class = UserCreateForm
    template_name = 'dashboard/users/form.html'
    success_url = reverse_lazy('dashboard:user_list')

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs['request'] = self.request
        return kwargs
    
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

    def get_object(self, queryset=None):
        target = super().get_object(queryset)
        require_administer(self.request.user, target)  # an e-mail change can take an account over
        return target

    form_class = UserUpdateForm
    template_name = 'dashboard/users/form.html'
    success_url = reverse_lazy('dashboard:user_list')

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs['request'] = self.request
        return kwargs
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['page_title'] = 'Modifier Utilisateur'
        context['action'] = 'update'
        return context
    
    def form_valid(self, form):
        if self.object.role == 'admin' and (
            not form.cleaned_data.get('is_active') or form.cleaned_data.get('role') != 'admin'
        ) and User.objects.filter(role='admin', is_active=True).exclude(pk=self.object.pk).count() == 0:
            form.add_error(None, "Le dernier administrateur actif ne peut pas être désactivé ou rétrogradé.")
            return self.form_invalid(form)
        messages.success(self.request, 'Utilisateur modifié avec succès.')
        return super().form_valid(form)


class UserDeleteView(AdminOnlyMixin, DashboardAccessMixin, DeleteView):
    """Suppression d'un utilisateur"""
    model = User
    template_name = 'dashboard/users/confirm_delete.html'
    success_url = reverse_lazy('dashboard:user_list')

    def dispatch(self, request, *args, **kwargs):
        if request.user.is_authenticated and request.user.pk == kwargs['pk']:
            messages.error(request, "Vous ne pouvez pas supprimer votre propre compte.")
            return redirect('dashboard:user_detail', pk=kwargs['pk'])
        return super().dispatch(request, *args, **kwargs)

    def form_valid(self, form):
        if self.object.role == 'admin' and User.objects.filter(role='admin', is_active=True).exclude(pk=self.object.pk).count() == 0:
            messages.error(self.request, "Le dernier administrateur actif ne peut pas être supprimé.")
            return redirect('dashboard:user_detail', pk=self.object.pk)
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


class FeedbackDeleteView(ContentAccessMixin, DeleteRecordView):
    model = Feedback
    success_url = 'dashboard:feedback_list'
    success_message = 'Avis supprimé.'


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
