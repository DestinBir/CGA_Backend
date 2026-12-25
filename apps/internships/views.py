from django.conf import settings
from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin, UserPassesTestMixin
from django.core.mail import send_mail
from django.db import transaction
from django.db.models import Count, Q
from django.http import Http404, HttpResponse
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse, reverse_lazy
from django.utils import timezone
from django.utils.decorators import method_decorator
from django.views.generic import CreateView, DeleteView, DetailView, FormView, ListView, TemplateView, UpdateView, View
import logging

from apps.core.utils.ip import client_ip
from apps.core.utils.ratelimit import rate_limit
from apps.training.services import masked

from apps.accounts.models import User
from apps.dashboard.models import Conversation, Notification

from apps.website.models import JobApplication
from .forms import CertificateVerificationForm, InternshipApplicationForm, InternshipForm, RemarkForm, TaskForm
from .models import Certificate, CertificateVerification, Department, Intern, Internship, InternshipCategory, Mentor, Remark, Task
from .pdf import attach_certificate_pdf, render_certificate_pdf, render_certificate_png


STAFF_ROLES = ('admin', 'direction', 'marketing', 'project_manager')
logger = logging.getLogger(__name__)


def auto_complete_interns(queryset=None):
    today = timezone.localdate()
    interns = queryset if queryset is not None else Intern.objects.all()
    ids = list(interns.filter(end_date__lte=today, status='active').values_list('pk', flat=True))
    updated = 0
    for pk in ids:
        with transaction.atomic():
            intern = Intern.objects.select_for_update().filter(
                pk=pk, end_date__lte=today, status='active',
            ).first()
            if intern:
                intern.status = 'completed'
                intern.completion_percentage = 100
                intern.save(update_fields=['status', 'completion_percentage'])
                updated += 1
    if updated:
        logger.info(f'Auto-completed {updated} intern(s) whose end date has passed.')
    return updated


class InternshipListView(ListView):
    model = Internship
    template_name = 'internships/public/list.html'
    context_object_name = 'internships'
    paginate_by = 9

    def get_queryset(self):
        queryset = (
            Internship.objects.filter(status='published')
            .select_related('department', 'category')
            .order_by('-published_at', '-created_at')
        )
        search = self.request.GET.get('search')
        if search:
            queryset = queryset.filter(
                Q(title__icontains=search) |
                Q(description__icontains=search) |
                Q(required_skills__icontains=search) |
                Q(tags__icontains=search)
            )
        category = self.request.GET.get('category')
        if category:
            queryset = queryset.filter(category__slug=category)
        department = self.request.GET.get('department')
        if department:
            queryset = queryset.filter(department__slug=department)
        work_mode = self.request.GET.get('mode')
        if work_mode:
            queryset = queryset.filter(work_mode=work_mode)
        return queryset

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['page_title'] = 'Offres de stage'
        context['categories'] = InternshipCategory.objects.filter(is_active=True)
        context['departments'] = Department.objects.filter(is_active=True)
        context['work_modes'] = Internship.WORK_MODE_CHOICES
        return context


class InternshipDetailView(DetailView):
    model = Internship
    template_name = 'internships/public/detail.html'
    context_object_name = 'internship'
    slug_field = 'slug'

    def get_queryset(self):
        return Internship.objects.filter(status='published').select_related('department', 'category')

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['page_title'] = self.object.title
        context['related_internships'] = Internship.objects.filter(
            status='published',
            category=self.object.category,
        ).exclude(pk=self.object.pk)[:3]
        return context


@method_decorator(rate_limit(key='internship_apply', max_requests=5, period=60), name='post')
class InternshipApplyView(CreateView):
    model = JobApplication
    form_class = InternshipApplicationForm
    template_name = 'internships/public/apply.html'

    def dispatch(self, request, *args, **kwargs):
        self.internship = get_object_or_404(Internship, slug=kwargs['slug'], status='published')
        if not self.internship.is_open:
            messages.error(request, 'Cette offre de stage n’accepte plus de candidatures.')
            return redirect(self.internship.get_absolute_url())
        return super().dispatch(request, *args, **kwargs)

    def get_initial(self):
        initial = super().get_initial()
        initial['application_type'] = 'internship'
        return initial

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['internship'] = self.internship
        context['page_title'] = f'Candidature - {self.internship.title}'
        return context

    def form_valid(self, form):
        form.instance.application_type = 'internship'
        form.instance.internship = self.internship
        form.instance.desired_position = self.internship.title
        if self.request.user.is_authenticated:
            form.instance.applicant = self.request.user
        response = super().form_valid(form)
        self._send_notifications(self.object)
        messages.success(self.request, 'Votre candidature a été envoyée avec succès. Un email de confirmation vous a été envoyé.')
        return response

    def get_success_url(self):
        return reverse('internships:detail', kwargs={'slug': self.internship.slug})

    def _send_notifications(self, application):
        subject = f'Candidature reçue - {application.internship.title}'
        message = (
            f'Bonjour {application.full_name},\n\n'
            f'Votre candidature pour le stage "{application.internship.title}" a bien été reçue.\n'
            'Notre équipe reviendra vers vous après analyse.\n\n'
            'Cordialement,\nL’équipe CGA'
        )
        try:
            from apps.core.notifications.email import send_email_async
            send_email_async(subject, [application.email], html_message=message.replace('\n', '<br>'), from_email=settings.DEFAULT_FROM_EMAIL)
        except Exception as exc:
            logger.exception('Failed to send internship confirmation email for application %s: %s', application.pk, exc)

        recipients = User.objects.filter(is_active=True, role__in=STAFF_ROLES)
        Notification.objects.bulk_create([
            Notification(
                user=user,
                title='Nouvelle candidature stage',
                message=f'{application.full_name} a postulé à {application.internship.title}.',
                notification_type='general',
                link=reverse('internships:dashboard_application_detail', kwargs={'pk': application.pk}),
            )
            for user in recipients
        ])


class InternshipPortalMixin(LoginRequiredMixin, UserPassesTestMixin):
    def test_func(self):
        if not self.request.user.is_authenticated:
            return False
        if self.request.user.can_access_internship_portal:
            return True
        return Intern.objects.filter(user=self.request.user).exists()

    def handle_no_permission(self):
        messages.error(self.request, "Cette section est réservée aux stagiaires.")
        return redirect('dashboard:home')


class ApplicantDashboardView(InternshipPortalMixin, TemplateView):
    template_name = 'internships/dashboard/applicant_dashboard.html'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['page_title'] = 'Mes stages'
        context['applications'] = JobApplication.objects.filter(
            Q(applicant=self.request.user) | Q(email__iexact=self.request.user.email),
            application_type='internship',
        ).select_related('internship', 'internship__department')
        context['certificates'] = Certificate.objects.filter(intern__user=self.request.user).select_related('intern', 'intern__internship')
        context['notifications'] = self.request.user.notifications.filter(is_read=False)[:10]

        interns = Intern.objects.filter(user=self.request.user).select_related('mentor', 'mentor__user', 'internship').prefetch_related('tasks')
        auto_complete_interns(interns)
        context['interns'] = interns

        selected_id = self.request.GET.get('intern_id')
        if selected_id:
            selected = interns.filter(pk=selected_id).first()
        elif interns.count() == 1:
            selected = interns.first()
        else:
            selected = None

        if selected and selected.access_expired:
            messages.warning(self.request, "Votre stage est terminé depuis plus de 20 jours, l'accès au portail est limité.")
            selected = None

        context['selected_intern'] = selected
        if selected:
            context['portal_tasks'] = selected.tasks.all()
            if selected.mentor:
                existing = selected.mentor.user.conversations.filter(participants=self.request.user)
                context['mentor_conversation'] = existing.first()
        return context


class MentorTaskToggleView(LoginRequiredMixin, View):
    def post(self, request, pk):
        task = get_object_or_404(Task, pk=pk)
        mentor = Mentor.objects.filter(user=request.user).first()
        if not request.user.can_manage_internships and (not mentor or task.intern.mentor != mentor):
            raise Http404
        new_status = 'done' if task.status != 'done' else 'todo'
        task.status = new_status
        if new_status == 'done':
            task.completed_at = timezone.now()
        else:
            task.completed_at = None
        task.save(update_fields=['status', 'completed_at'])
        task.intern.recalc_completion()
        return redirect('internships:mentor_dashboard')


class InternMentorChatView(InternshipPortalMixin, View):
    def get(self, request):
        intern_qs = Intern.objects.filter(user=request.user).select_related('mentor', 'mentor__user', 'internship')
        intern_id = request.GET.get('intern_id')
        if intern_id:
            intern = get_object_or_404(intern_qs, pk=intern_id)
        else:
            intern = intern_qs.first()
        if not intern:
            messages.error(request, 'Aucun stage trouvé.')
            return redirect('internships:applicant_dashboard')
        if intern.access_expired:
            messages.error(request, "Accès expiré. Le stage est terminé depuis plus de 20 jours.")
            return redirect('internships:applicant_dashboard')
        mentor = intern.mentor
        if not mentor:
            messages.error(request, 'Aucun mentor assigné.')
            return redirect('internships:applicant_dashboard')
        conversation = Conversation.objects.filter(participants=request.user).filter(participants=mentor.user).first()
        if not conversation:
            conversation = Conversation.objects.create(
                subject=f'Stage — {intern.internship}',
                created_by=request.user,
            )
            conversation.participants.add(request.user, mentor.user)
        return redirect('dashboard:conversation_detail', pk=conversation.pk)


class InternDirectoryView(ListView):
    model = Intern
    template_name = 'internships/public/intern_directory.html'
    context_object_name = 'interns'
    paginate_by = 12

    def get_queryset(self):
        queryset = Intern.objects.filter(is_public=True).select_related('internship', 'internship__department', 'mentor')
        search = self.request.GET.get('search')
        if search:
            queryset = queryset.filter(
                Q(full_name__icontains=search) |
                Q(university__icontains=search) |
                Q(skills__icontains=search) |
                Q(country__icontains=search)
            )
        department = self.request.GET.get('department')
        if department:
            queryset = queryset.filter(internship__department__slug=department)
        status = self.request.GET.get('status')
        if status:
            queryset = queryset.filter(status=status)
        return queryset

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['page_title'] = 'Stagiaires'
        context['departments'] = Department.objects.filter(is_active=True)
        context['statuses'] = Intern.STATUS_CHOICES
        return context


class InternProfileView(DetailView):
    model = Intern
    template_name = 'internships/public/intern_profile.html'
    context_object_name = 'intern'
    slug_field = 'slug'

    def get_queryset(self):
        return Intern.objects.filter(is_public=True).select_related('internship', 'internship__department', 'mentor', 'mentor__user')

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        certificate = Certificate.objects.filter(status='issued', intern=self.object).select_related('intern').first()
        context['interns_certificates'] = {self.object.pk: certificate} if certificate else {}
        return context


@method_decorator(rate_limit('certificate-check', max_requests=20, period=300), name='post')
class CertificateVerifyView(FormView):
    template_name = 'internships/public/certificate_verify.html'
    form_class = CertificateVerificationForm

    def form_valid(self, form):
        query = form.cleaned_data['query'].strip()
        certificate = Certificate.objects.exclude(status='draft').filter(Q(certificate_number__iexact=query) | Q(uuid__iexact=query)).first()
        CertificateVerification.objects.create(
            certificate=certificate,
            query=query,
            is_valid=bool(certificate and certificate.status == 'issued'),
            ip_address=client_ip(self.request),
            user_agent=self.request.META.get('HTTP_USER_AGENT', '')[:300],
        )
        if certificate:
            return redirect('internships:certificate_verify_result', uuid=certificate.uuid)
        messages.error(self.request, 'Aucun certificat ne correspond à cette recherche.')
        return self.form_invalid(form)


class CertificateVerifyResultView(DetailView):
    model = Certificate
    template_name = 'internships/public/certificate_result.html'
    context_object_name = 'certificate'
    slug_field = 'uuid'
    slug_url_kwarg = 'uuid'

    def get_queryset(self):
        return Certificate.objects.exclude(status='draft').select_related('intern', 'intern__internship', 'intern__internship__department')

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        user = self.request.user
        intern = self.object.intern
        context['can_view_certificate_file'] = user.is_authenticated and (
            user.can_manage_internships
            or intern.user_id == user.pk
            or (intern.mentor_id and intern.mentor.user_id == user.pk)
        )
        # Numbers follow each other: without this, anyone could list every former intern.
        context['holder'] = intern.full_name if context['can_view_certificate_file'] or intern.is_public else masked(intern.full_name)
        return context


class DashboardCertificateDetailView(LoginRequiredMixin, DetailView):
    model = Certificate
    template_name = 'internships/dashboard/certificate_detail.html'
    context_object_name = 'certificate'
    slug_field = 'uuid'
    slug_url_kwarg = 'uuid'

    def get_queryset(self):
        certificates = Certificate.objects.select_related(
            'intern', 'intern__internship', 'intern__internship__department', 'intern__mentor'
        )
        if not self.request.user.can_manage_internships:
            certificates = certificates.filter(
                Q(intern__user=self.request.user) | Q(intern__mentor__user=self.request.user)
            )
        return certificates

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        intern = self.object.intern
        is_staff_or_mentor = self.request.user.can_manage_internships or (
            intern.mentor_id and intern.mentor.user_id == self.request.user.pk
        )
        context['back_url'] = (
            reverse('internships:dashboard_intern_detail', kwargs={'pk': intern.pk})
            if is_staff_or_mentor else reverse('internships:applicant_dashboard')
        )
        return context


class CertificateDownloadView(View):
    def get(self, request, *args, **kwargs):
        certificate = get_object_or_404(Certificate, pk=kwargs['pk'], status='issued')
        intern = certificate.intern
        is_staff = request.user.is_authenticated and request.user.can_manage_internships
        is_owner = request.user.is_authenticated and intern.user_id == request.user.pk
        is_mentor = request.user.is_authenticated and intern.mentor_id and intern.mentor.user_id == request.user.pk
        if not (is_staff or is_owner or is_mentor):
            return redirect('accounts:login')
        pdf_bytes = render_certificate_pdf(certificate, request=request)
        response = HttpResponse(pdf_bytes, content_type='application/pdf')
        response['Content-Disposition'] = f'attachment; filename="{certificate.certificate_number}.pdf"'
        return response


class CertificatePreviewView(View):
    """Vue de prévisualisation du certificat au format PNG (affichage inline)."""

    def get(self, request, *args, **kwargs):
        certificate = get_object_or_404(Certificate, pk=kwargs['pk'], status='issued')
        intern = certificate.intern
        is_staff = request.user.is_authenticated and request.user.can_manage_internships
        is_owner = request.user.is_authenticated and intern.user_id == request.user.pk
        is_mentor = request.user.is_authenticated and intern.mentor_id and intern.mentor.user_id == request.user.pk
        if not (is_staff or is_owner or is_mentor):
            return redirect('accounts:login')
        try:
            png_bytes = render_certificate_png(certificate)
        except Exception as exc:
            logger.warning('Prévisualisation cairo impossible (%s), fallback placeholder.', exc)
            return HttpResponse(status=404)
        response = HttpResponse(png_bytes, content_type='image/png')
        response['Cache-Control'] = 'max-age=3600'
        return response


class InternshipStaffMixin(LoginRequiredMixin, UserPassesTestMixin):
    def test_func(self):
        return self.request.user.is_authenticated and self.request.user.can_manage_internships

    def handle_no_permission(self):
        messages.error(self.request, "Vous n'avez pas l'autorisation d'accéder à cette section.")
        return redirect('dashboard:home')


class InternDetailStaffOrMentorMixin(LoginRequiredMixin, UserPassesTestMixin):
    def test_func(self):
        if not self.request.user.is_authenticated:
            return False
        if self.request.user.can_manage_internships:
            return True
        mentor = Mentor.objects.filter(user=self.request.user).first()
        if not mentor:
            return False
        intern = self.get_object()
        return intern.mentor == mentor

    def handle_no_permission(self):
        messages.error(self.request, "Vous n'avez pas l'autorisation d'accéder à cette section.")
        return redirect('dashboard:home')


class DashboardInternshipListView(InternshipStaffMixin, ListView):
    model = Internship
    template_name = 'internships/dashboard/internship_list.html'
    paginate_by = 20

    def get_queryset(self):
        queryset = Internship.objects.select_related('department', 'category').annotate(application_total=Count('job_applications')).order_by('-created_at')
        search = self.request.GET.get('search')
        if search:
            queryset = queryset.filter(title__icontains=search)
        status = self.request.GET.get('status')
        if status:
            queryset = queryset.filter(status=status)
        return queryset


class DashboardInternshipCreateView(InternshipStaffMixin, CreateView):
    model = Internship
    form_class = InternshipForm
    template_name = 'internships/dashboard/internship_form.html'
    success_url = reverse_lazy('internships:dashboard_list')

    def form_valid(self, form):
        form.instance.created_by = self.request.user
        form.instance.updated_by = self.request.user
        messages.success(self.request, 'Offre de stage créée.')
        return super().form_valid(form)


class DashboardInternshipUpdateView(InternshipStaffMixin, UpdateView):
    model = Internship
    form_class = InternshipForm
    template_name = 'internships/dashboard/internship_form.html'
    success_url = reverse_lazy('internships:dashboard_list')

    def form_valid(self, form):
        form.instance.updated_by = self.request.user
        messages.success(self.request, 'Offre de stage mise à jour.')
        return super().form_valid(form)


class DashboardInternshipDeleteView(InternshipStaffMixin, DeleteView):
    model = Internship
    template_name = 'internships/dashboard/internship_confirm_delete.html'
    success_url = reverse_lazy('internships:dashboard_list')

    def delete(self, request, *args, **kwargs):
        messages.success(request, 'Offre de stage supprimée.')
        return super().delete(request, *args, **kwargs)


class DashboardInternshipBulkDeleteView(InternshipStaffMixin, View):
    success_url = reverse_lazy('internships:dashboard_list')

    def post(self, request):
        ids = request.POST.getlist('selected_ids')
        if not ids:
            messages.warning(request, 'Aucune offre de stage sélectionnée.')
            return redirect(self.success_url)
        count, _ = Internship.objects.filter(pk__in=ids).delete()
        messages.success(request, f'{count} offre(s) de stage supprimée(s) avec succès.')
        return redirect(self.success_url)


class DashboardInternshipDetailView(InternshipStaffMixin, DetailView):
    model = Internship
    template_name = 'internships/dashboard/internship_detail.html'


class DashboardApplicationListView(InternshipStaffMixin, ListView):
    model = JobApplication
    template_name = 'internships/dashboard/application_list.html'
    paginate_by = 25

    def get_queryset(self):
        queryset = JobApplication.objects.filter(application_type='internship').select_related('internship', 'internship__department')
        search = self.request.GET.get('search')
        if search:
            queryset = queryset.filter(Q(first_name__icontains=search) | Q(last_name__icontains=search) | Q(email__icontains=search))
        status = self.request.GET.get('status')
        if status:
            queryset = queryset.filter(status=status)
        return queryset


class DashboardApplicationDetailView(InternshipStaffMixin, DetailView):
    model = JobApplication
    template_name = 'internships/dashboard/application_detail.html'
    context_object_name = 'application'

    def get_queryset(self):
        return JobApplication.objects.filter(application_type='internship')

    def post(self, request, *args, **kwargs):
        application = self.get_object()
        new_status = request.POST.get('status')
        STATUS_CHOICES = dict(JobApplication.STATUS_CHOICES)
        if new_status in STATUS_CHOICES:
            old_status = application.status
            application.status = new_status
            application.save(update_fields=['status', 'updated_at'])
            if old_status != new_status:
                messages.success(request, 'Statut de candidature mis à jour.')
        return redirect('internships:dashboard_application_detail', pk=application.pk)


class MentorProgressDashboardView(LoginRequiredMixin, ListView):
    model = Intern
    template_name = 'internships/dashboard/mentor_dashboard.html'
    context_object_name = 'interns'
    paginate_by = 12

    def get_queryset(self):
        queryset = Intern.objects.select_related('internship', 'mentor', 'mentor__user').prefetch_related('weekly_reports', 'tasks', 'evaluations', 'remarks')
        if not self.request.user.can_manage_internships:
            mentor = Mentor.objects.filter(user=self.request.user).first()
            if not mentor:
                raise Http404
            queryset = queryset.filter(mentor=mentor)
        auto_complete_interns(queryset)
        return queryset

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['remark_form'] = RemarkForm()
        return context

    def post(self, request, *args, **kwargs):
        form = RemarkForm(request.POST)
        intern_id = request.POST.get('intern_id')
        if form.is_valid() and intern_id:
            intern = get_object_or_404(Intern, pk=intern_id)
            if not request.user.can_manage_internships:
                mentor = Mentor.objects.filter(user=request.user).first()
                if not mentor or intern.mentor != mentor:
                    raise Http404
            remark = form.save(commit=False)
            remark.intern = intern
            remark.author = request.user
            remark.save()
            messages.success(request, 'Remarque ajoutée.')
        return redirect('internships:mentor_dashboard')


class DashboardInternListView(InternshipStaffMixin, ListView):
    model = Intern
    template_name = 'internships/dashboard/intern_list.html'
    context_object_name = 'interns'
    paginate_by = 25

    def get_queryset(self):
        queryset = Intern.objects.select_related('internship', 'mentor').order_by('-created_at')
        auto_complete_interns(queryset)
        search = self.request.GET.get('search')
        if search:
            queryset = queryset.filter(Q(full_name__icontains=search) | Q(university__icontains=search))
        status = self.request.GET.get('status')
        if status:
            queryset = queryset.filter(status=status)
        return queryset


class DashboardInternDetailView(InternDetailStaffOrMentorMixin, DetailView):
    model = Intern
    template_name = 'internships/dashboard/intern_detail.html'
    context_object_name = 'intern'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        intern = self.object
        if auto_complete_interns(Intern.objects.filter(pk=intern.pk)):
            intern.refresh_from_db()
        context['page_title'] = intern.full_name
        certificate = getattr(intern, 'certificate', None)
        if certificate and certificate.status == 'issued' and not certificate.pdf:
            try:
                attach_certificate_pdf(certificate)
            except Exception as exc:
                logger.warning('Génération automatique du PDF du certificat %s impossible: %s', certificate, exc)
        context['certificate'] = certificate
        context['evaluations'] = intern.evaluations.select_related('mentor').all()
        context['weekly_reports'] = intern.weekly_reports.all()[:5]
        context['remarks'] = intern.remarks.select_related('author').all()
        context['remark_form'] = RemarkForm()
        context['tasks'] = intern.tasks.all()
        context['task_form'] = TaskForm()
        context['is_mentor'] = hasattr(self.request.user, 'mentor_profile')
        return context

    def post(self, request, *args, **kwargs):
        intern = self.get_object()
        if 'add_remark' in request.POST:
            form = RemarkForm(request.POST)
            if form.is_valid():
                remark = form.save(commit=False)
                remark.intern = intern
                remark.author = request.user
                remark.save()
                messages.success(request, 'Remarque ajoutée.')
        elif 'add_task' in request.POST:
            task_form = TaskForm(request.POST)
            if task_form.is_valid():
                task = task_form.save(commit=False)
                task.intern = intern
                task.save()
                intern.recalc_completion()
                messages.success(request, 'Tâche ajoutée.')
            else:
                messages.error(request, 'Erreur lors de l\'ajout de la tâche.')
        return redirect('internships:dashboard_intern_detail', pk=intern.pk)


class DashboardInternCreateView(InternshipStaffMixin, CreateView):
    model = Intern
    fields = [
        'internship', 'mentor', 'full_name', 'university', 'country', 'bio',
        'skills', 'projects', 'achievements', 'github', 'linkedin', 'portfolio',
        'start_date', 'end_date', 'completion_percentage', 'status', 'is_public',
    ]
    template_name = 'internships/dashboard/intern_form.html'
    context_object_name = 'intern'

    def form_valid(self, form):
        form.instance.created_by = self.request.user
        form.instance.updated_by = self.request.user
        messages.success(self.request, 'Stagiaire créé.')
        return super().form_valid(form)

    def get_success_url(self):
        return reverse_lazy('internships:dashboard_intern_detail', kwargs={'pk': self.object.pk})


class DashboardInternUpdateView(InternshipStaffMixin, UpdateView):
    model = Intern
    fields = [
        'internship', 'mentor', 'full_name', 'university', 'country', 'bio',
        'skills', 'projects', 'achievements', 'github', 'linkedin', 'portfolio',
        'start_date', 'end_date', 'completion_percentage', 'status', 'is_public',
    ]
    template_name = 'internships/dashboard/intern_form.html'
    context_object_name = 'intern'

    def get_success_url(self):
        return reverse_lazy('internships:dashboard_intern_detail', kwargs={'pk': self.object.pk})

    def form_valid(self, form):
        form.instance.updated_by = self.request.user
        messages.success(self.request, 'Stagiaire mis à jour.')
        return super().form_valid(form)


class DashboardInternDeleteView(InternshipStaffMixin, DeleteView):
    model = Intern
    template_name = 'internships/dashboard/intern_confirm_delete.html'
    context_object_name = 'intern'
    success_url = reverse_lazy('internships:dashboard_intern_list')

    def delete(self, request, *args, **kwargs):
        messages.success(request, 'Stagiaire supprimé.')
        return super().delete(request, *args, **kwargs)


class DashboardInternSendCertificateView(InternshipStaffMixin, View):
    def post(self, request, pk):
        intern = get_object_or_404(Intern, pk=pk)
        if intern.status != 'completed':
            messages.error(request, "Le stage doit être terminé avant de générer un certificat.")
            return redirect('internships:dashboard_intern_detail', pk=intern.pk)
        certificate, created = Certificate.objects.get_or_create(
            intern=intern,
            defaults={
                'created_by': request.user,
                'updated_by': request.user,
            },
        )
        if certificate.status != 'issued':
            messages.error(request, "Ce certificat n'est pas émis et ne peut pas être transmis.")
            return redirect('internships:dashboard_intern_detail', pk=intern.pk)
        if not certificate.pdf:
            from .pdf import attach_certificate_pdf
            attach_certificate_pdf(certificate)

        if intern.user:
            Notification.objects.create(
                user=intern.user,
                title='Certificat disponible',
                message=f'Votre certificat pour {intern.internship.title} est prêt.',
                notification_type='general',
                link=reverse('internships:certificate_verify_result', kwargs={'uuid': certificate.uuid}),
            )

        if intern.user:
            messages.success(request, f'Certificat {certificate.certificate_number} disponible. Le stagiaire a été notifié.')
        else:
            messages.success(request, f'Certificat {certificate.certificate_number} disponible. Aucun compte stagiaire à notifier.')
        return redirect('internships:dashboard_intern_detail', pk=intern.pk)
