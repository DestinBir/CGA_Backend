from django import forms
from django.http import HttpResponse

from apps.erp.resource import Action, Child, Resource, register, register_module

from . import services
from .models import (
    Assessment, AssessmentResult, CertificateTemplate, Course, Enrollment, Instructor, Participant, Program, TrainingCertificate, TrainingCohort,
    TrainingResource,
)

register_module('training', 'Formations et certificats', 'fa-certificate', 28)


class Base(Resource):
    module = 'training'


def download(certificate, user):
    from .pdf import render
    response = HttpResponse(render(certificate), content_type='application/pdf')
    response['Content-Disposition'] = f'attachment; filename="{certificate.number}.pdf"'
    return response


@register
class ProgramResource(Base):
    model, slug, noun, icon = Program, 'programs', 'program', 'fa-layer-group'
    list_display = ('title', 'level', ('Heures', 'hours'), 'is_public')
    list_filter = ('level', 'is_public')
    search_fields = ('title', 'summary')
    fields = ('title', 'slug', 'summary', 'level', 'is_public', 'description', 'objectives')
    children = (Child(('training', 'courses'), 'program'), Child(('training', 'cohorts'), 'program'))


@register
class CourseResource(Base):
    model, slug, noun, icon = Course, 'courses', 'course', 'fa-book-open'
    list_display = ('title', 'program', 'order', 'hours')
    list_filter = ('program',)
    search_fields = ('title',)
    select_related = ('program',)
    fields = ('program', 'title', 'order', 'hours', 'description')
    children = (Child(('training', 'resources'), 'course'),)


@register
class SupportResource(Base):
    model, slug, noun, icon = TrainingResource, 'resources', 'training_resource', 'fa-paperclip'
    list_display = ('title', 'course', 'file', 'url')
    search_fields = ('title', 'course__title')
    select_related = ('course',)
    fields = ('course', 'title', 'file', 'url')


@register
class InstructorResource(Base):
    model, slug, noun, icon = Instructor, 'instructors', 'instructor', 'fa-chalkboard-user'
    list_display = ('full_name', 'expertise', 'email', 'is_active')
    search_fields = ('full_name', 'expertise')
    fields = ('full_name', 'user', 'email', 'expertise', 'is_active')


@register
class CohortResource(Base):
    model, slug, noun, icon = TrainingCohort, 'cohorts', 'cohort', 'fa-users-rectangle'
    list_display = ('name', 'program', 'start_date', 'end_date', 'mode', ('Places libres', 'seats_left'), 'status')
    list_filter = ('status', 'program', 'mode')
    search_fields = ('name', 'program__title')
    select_related = ('program',)
    date_field = calendar_field = 'start_date'
    fields = ('program', 'name', 'instructors', 'start_date', 'end_date', 'capacity', 'mode', 'location', 'price', 'status')
    children = (Child(('training', 'enrollments'), 'cohort'), Child(('training', 'assessments'), 'cohort'))
    actions = (Action('certify', 'Délivrer les certificats', services.issue_all, 'approve', lambda c: c.status in ('in_progress', 'completed'), icon='fa-award',
                      confirm='Un certificat sera délivré à chaque participant qui a réussi.'),)


@register
class ParticipantResource(Base):
    model, slug, noun, icon = Participant, 'participants', 'participant', 'fa-user-graduate'
    list_display = ('full_name', 'email', 'phone', 'organization')
    search_fields = ('full_name', 'email', 'organization')
    fields = ('full_name', 'email', 'phone', 'organization', 'user')
    children = (Child(('training', 'enrollments'), 'participant'),)


@register
class EnrollmentResource(Base):
    model, slug, noun, icon = Enrollment, 'enrollments', 'enrollment', 'fa-clipboard-list'
    list_display = ('participant', 'cohort', 'status', 'attendance_percent', ('Moyenne / 100', 'average'), 'created_at')
    list_filter = ('status', 'cohort')
    search_fields = ('participant__full_name', 'participant__email')
    select_related = ('participant', 'cohort__program')
    date_field = 'created_at'
    fields = ('cohort', 'participant', 'attendance_percent', 'motivation')
    detail_fields = ('cohort', 'participant', 'status', 'attendance_percent', ('Moyenne / 100', 'average'), 'motivation')
    children = (Child(('training', 'results'), 'enrollment'), Child(('training', 'certificates'), 'enrollment'))
    actions = (Action('confirm', 'Confirmer', services.confirm, 'update', lambda e: e.status == 'pending', style='primary', icon='fa-check'),
               Action('decide', 'Prononcer le résultat', services.decide, 'approve', lambda e: e.status in ('confirmed', 'failed'), style='primary', icon='fa-gavel'),
               Action('issue', 'Délivrer le certificat', services.issue, 'approve', lambda e: e.status == 'completed' and not hasattr(e, 'certificate'),
                      fields=lambda e: {'template': forms.ModelChoiceField(CertificateTemplate.objects.all(), label='Modèle')}, style='primary', icon='fa-award'),
               Action('withdraw', 'Abandon', services.withdraw, 'update', lambda e: e.status in ('pending', 'confirmed'), icon='fa-ban'))

    def is_locked(self, obj):
        return obj.status in ('completed', 'withdrawn')


@register
class AssessmentResource(Base):
    model, slug, noun, icon = Assessment, 'assessments', 'assessment', 'fa-file-pen'
    list_display = ('title', 'cohort', 'kind', 'date', 'max_score', 'weight')
    list_filter = ('kind', 'cohort')
    search_fields = ('title',)
    select_related = ('cohort__program',)
    date_field = calendar_field = 'date'
    fields = ('cohort', 'course', 'title', 'kind', 'date', 'max_score', 'weight')
    children = (Child(('training', 'results'), 'assessment'),)


@register
class ResultResource(Base):
    model, slug, noun, icon = AssessmentResult, 'results', 'result', 'fa-square-poll-vertical'
    list_display = ('enrollment', 'assessment', 'score', 'comment')
    list_filter = ('assessment',)
    search_fields = ('enrollment__participant__full_name', 'assessment__title')
    select_related = ('enrollment__participant', 'enrollment__cohort__program', 'assessment')
    fields = ('assessment', 'enrollment', 'score', 'comment')

    def is_locked(self, obj):
        return obj.enrollment.status == 'completed'


@register
class TemplateResource(Base):
    model, slug, noun, icon = CertificateTemplate, 'certificate-templates', 'certificate_template', 'fa-palette'
    list_display = ('name', 'heading', 'signatory_name', 'is_default')
    fields = ('name', 'heading', 'signatory_name', 'signatory_title', 'accent', 'is_default', 'body')


@register
class CertificateResource(Base):
    model, slug, noun, icon = TrainingCertificate, 'certificates', 'certificate', 'fa-award'
    list_display = ('number', 'recipient_name', 'title', 'issued_on', 'status')
    list_filter = ('status',)
    search_fields = ('number', 'recipient_name', 'title')
    date_field = 'issued_on'
    detail_fields = ('number', 'recipient_name', 'title', 'issued_on', 'status', 'template', 'enrollment', 'revoked_at', 'revoked_reason', 'body')
    can_create = can_update = can_delete = False
    actions = (Action('pdf', 'Télécharger le PDF', download, 'view', style='primary', icon='fa-file-pdf'),
               Action('revoke', 'Révoquer', services.revoke, 'approve', lambda c: c.status == 'issued', fields=lambda c: {'reason': forms.CharField(label='Motif', max_length=255)}, style='danger', icon='fa-ban'),
               Action('reinstate', 'Rétablir', services.reinstate, 'approve', lambda c: c.status == 'revoked', icon='fa-rotate-left'))
