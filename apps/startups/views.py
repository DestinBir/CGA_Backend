from datetime import timedelta
from decimal import Decimal

from django.db.models import Count, Q, Sum
from django.http import Http404
from django.shortcuts import get_object_or_404
from django.contrib import messages
from django.urls import reverse, reverse_lazy
from django.utils import timezone
from django.views.generic import CreateView, DeleteView, DetailView, ListView, UpdateView

from apps.core.mixins import SafeDeleteMixin
from apps.dashboard.views import RoleRequiredMixin

from .forms import (
    CohortForm, FounderForm, FundingRoundForm, MentoringSessionForm, StartupForm, StartupKPIForm,
    StartupMilestoneForm,
)
from .models import (
    Cohort, Founder, FundingRound, MentoringSession, Startup, StartupKPI, StartupMilestone,
)

STARTUP_ROLES = ('admin', 'direction', 'project_manager')


class StartupAccessMixin(RoleRequiredMixin):
    permission = 'startups.manage_startups'
    permission_denied_message = "Accès réservé à la direction, aux responsables projet et aux administrateurs."


# ---------------------------------------------------------------- startups

class StartupListView(StartupAccessMixin, ListView):
    model = Startup
    template_name = 'dashboard/startups/list.html'
    context_object_name = 'startups'
    paginate_by = 20

    def get_queryset(self):
        qs = Startup.objects.select_related('cohort', 'manager').annotate(
            founder_count=Count('founders', distinct=True),
        )
        params = self.request.GET
        if params.get('q'):
            q = params['q'].strip()
            qs = qs.filter(Q(name__icontains=q) | Q(sector__icontains=q) | Q(founders__full_name__icontains=q)).distinct()
        for field in ('status', 'stage', 'relationship', 'health'):
            if params.get(field):
                qs = qs.filter(**{field: params[field]})
        if params.get('cohort'):
            qs = qs.filter(cohort_id=params['cohort'])
        return qs

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        all_startups = Startup.objects.all()
        closed_rounds = FundingRound.objects.filter(status='closed')
        context.update({
            'page_title': 'Startups',
            'stats': {
                'total': all_startups.count(),
                'active': all_startups.filter(status__in=Startup.ACTIVE_STATUSES).count(),
                'at_risk': all_startups.filter(status__in=Startup.ACTIVE_STATUSES)
                                       .exclude(health='on_track').count(),
                'invested': all_startups.aggregate(t=Sum('cga_investment'))['t'] or Decimal('0'),
                'raised': closed_rounds.aggregate(t=Sum('amount'))['t'] or Decimal('0'),
                'missing_kpis': self._missing_kpi_count(all_startups),
            },
            'cohorts': Cohort.objects.all(),
            'status_choices': Startup.STATUS_CHOICES,
            'stage_choices': Startup.STAGE_CHOICES,
            'relationship_choices': Startup.RELATIONSHIP_CHOICES,
            'health_choices': Startup.HEALTH_CHOICES,
            'filters': self.request.GET,
        })
        return context

    @staticmethod
    def _missing_kpi_count(startups):
        """Active startups that have not reported last month's KPIs."""
        first_of_month = timezone.localdate().replace(day=1)
        last_month = (first_of_month - timedelta(days=1)).replace(day=1)
        return startups.filter(status__in=Startup.ACTIVE_STATUSES).exclude(kpis__period__gte=last_month).count()


class StartupDetailView(StartupAccessMixin, DetailView):
    model = Startup
    template_name = 'dashboard/startups/detail.html'
    context_object_name = 'startup'

    def get_queryset(self):
        return Startup.objects.select_related('cohort', 'manager', 'client')

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        startup = self.object
        kpis = list(startup.kpis.all()[:12])
        context.update({
            'page_title': startup.name,
            'founders': startup.founders.all(),
            'kpis': kpis,
            'latest_kpi': kpis[0] if kpis else None,
            'previous_kpi': kpis[1] if len(kpis) > 1 else None,
            'funding_rounds': startup.funding_rounds.all(),
            'milestones': startup.milestones.all(),
            'sessions': startup.sessions.select_related('mentor')[:10],
        })
        return context


class StartupFormMixin(StartupAccessMixin):
    model = Startup
    form_class = StartupForm
    template_name = 'dashboard/startups/form.html'

    def get_success_url(self):
        return self.object.get_absolute_url()


class StartupCreateView(StartupFormMixin, CreateView):
    extra_context = {'page_title': 'Nouvelle startup'}

    def form_valid(self, form):
        form.instance.created_by = self.request.user
        messages.success(self.request, 'Startup créée avec succès.')
        return super().form_valid(form)


class StartupUpdateView(StartupFormMixin, UpdateView):
    extra_context = {'page_title': 'Modifier la startup'}

    def form_valid(self, form):
        messages.success(self.request, 'Startup mise à jour.')
        return super().form_valid(form)


class StartupDeleteView(StartupAccessMixin, SafeDeleteMixin, DeleteView):
    model = Startup
    template_name = 'dashboard/startups/confirm_delete.html'
    success_url = reverse_lazy('startups:list')
    success_message = 'Startup supprimée.'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['cancel_url'] = self.object.get_absolute_url()
        context['cascade_warning'] = True
        return context


# ---------------------------------------------------------------- cohorts

class CohortListView(StartupAccessMixin, ListView):
    model = Cohort
    template_name = 'dashboard/startups/cohort_list.html'
    context_object_name = 'cohorts'
    paginate_by = 20
    extra_context = {'page_title': 'Programmes'}

    def get_queryset(self):
        return Cohort.objects.annotate(
            startup_count=Count('startups', distinct=True),
            active_count=Count('startups', filter=Q(startups__status__in=Startup.ACTIVE_STATUSES), distinct=True),
        )


class CohortCreateView(StartupAccessMixin, CreateView):
    model = Cohort
    form_class = CohortForm
    template_name = 'dashboard/startups/child_form.html'
    success_url = reverse_lazy('startups:cohort_list')
    extra_context = {'page_title': 'Nouveau programme'}


class CohortUpdateView(StartupAccessMixin, UpdateView):
    model = Cohort
    form_class = CohortForm
    template_name = 'dashboard/startups/child_form.html'
    success_url = reverse_lazy('startups:cohort_list')
    extra_context = {'page_title': 'Modifier le programme'}


class CohortDeleteView(StartupAccessMixin, SafeDeleteMixin, DeleteView):
    model = Cohort
    template_name = 'dashboard/startups/confirm_delete.html'
    success_url = reverse_lazy('startups:cohort_list')
    success_message = 'Programme supprimé (les startups sont conservées).'
    extra_context = {'cancel_url': reverse_lazy('startups:cohort_list')}


# ---------------------------------------------------------------- child records
# One generic set of views serves founders, KPIs, funding, milestones and sessions.

CHILD_CONFIG = {
    'founder': (Founder, FounderForm, 'Fondateur'),
    'kpi': (StartupKPI, StartupKPIForm, 'Indicateurs du mois'),
    'funding': (FundingRound, FundingRoundForm, 'Levée de fonds'),
    'milestone': (StartupMilestone, StartupMilestoneForm, 'Jalon'),
    'session': (MentoringSession, MentoringSessionForm, 'Séance de mentorat'),
}


class ChildMixin(StartupAccessMixin):
    template_name = 'dashboard/startups/child_form.html'

    def dispatch(self, request, *args, **kwargs):
        try:
            self.model, self.child_form_class, self.label = CHILD_CONFIG[kwargs['kind']]
        except KeyError:
            raise Http404('Type inconnu')
        return super().dispatch(request, *args, **kwargs)

    def get_queryset(self):
        return self.model.objects.filter(startup_id=self.kwargs['startup_pk'])

    def get_startup(self):
        if not hasattr(self, '_startup'):
            self._startup = get_object_or_404(Startup, pk=self.kwargs['startup_pk'])
        return self._startup

    def get_success_url(self):
        return reverse('startups:detail', kwargs={'pk': self.kwargs['startup_pk']}) + f'#{self.kwargs["kind"]}'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['startup'] = self.get_startup()
        context['cancel_url'] = self.get_success_url()
        return context


class ChildFormMixin(ChildMixin):
    def get_form_class(self):
        return self.child_form_class


class ChildCreateView(ChildFormMixin, CreateView):
    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs['instance'] = self.model(startup=self.get_startup())
        return kwargs

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['page_title'] = f'{self.label} — ajouter'
        return context

    def form_valid(self, form):
        messages.success(self.request, f'{self.label} enregistré(e).')
        return super().form_valid(form)


class ChildUpdateView(ChildFormMixin, UpdateView):
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['page_title'] = f'{self.label} — modifier'
        return context

    def form_valid(self, form):
        messages.success(self.request, f'{self.label} mis(e) à jour.')
        return super().form_valid(form)


class ChildDeleteView(ChildMixin, SafeDeleteMixin, DeleteView):
    template_name = 'dashboard/startups/confirm_delete.html'
    success_message = 'Élément supprimé.'
