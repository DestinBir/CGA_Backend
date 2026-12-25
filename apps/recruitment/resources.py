from django import forms
from django.core.exceptions import ValidationError
from django.db.models import Q
from django.utils import timezone

from apps.erp.resource import Action, Child, Resource, register, register_module
from apps.website.models import JobListing

from . import services
from .models import (
    CandidateNote, Candidacy, Interview, InterviewEvaluation, JobCategory, JobOffer, Stage, StageHistory,
)

register_module('recruitment', 'Recrutement', 'fa-user-plus', 25)


class Base(Resource):
    module = 'recruitment'


@register
class ListingResource(Base):
    model, slug, noun, icon = JobListing, 'listings', 'listing', 'fa-bullhorn'
    list_display = ('title', 'job_type', 'experience_level', 'location', 'status', 'deadline', 'application_count')
    list_filter = ('status', 'job_type', 'experience_level')
    search_fields = ('title', 'description', 'location')
    date_field = calendar_field = 'deadline'
    fields = ('title', 'job_type', 'experience_level', 'service_pole', 'location', 'is_remote', 'salary_min',
              'salary_max', 'salary_currency', 'deadline', 'status', 'contact_email', 'contact_person',
              'short_description', 'description', 'required_skills', 'benefits')
    children = (Child(('recruitment', 'candidates'), 'listing'),)


@register
class CategoryResource(Base):
    model, slug, noun, icon = JobCategory, 'categories', 'category', 'fa-tags'
    list_display = ('name', 'listings')
    search_fields = ('name',)
    fields = ('name', 'listings', 'description')


@register
class CandidacyResource(Base):
    model, slug, noun, icon = Candidacy, 'candidates', 'application', 'fa-users-viewfinder'
    list_display = (('Candidat', 'application__full_name'), 'listing', 'stage', 'rating', 'recruiter',
                    ('E-mail', 'application__email'), 'created_at')
    list_filter = ('stage', 'listing', 'recruiter')
    search_fields = ('application__full_name', 'application__email', 'application__skills', 'listing__title')
    select_related = ('application', 'listing', 'recruiter')
    date_field = 'created_at'
    board_field = 'stage'
    fields = ('listing', 'recruiter', 'rating')
    detail_fields = ('stage', 'listing', 'recruiter', 'rating', ('E-mail', 'application__email'),
                     ('Téléphone', 'application__phone'), ('Niveau', 'application__get_experience_level_display'),
                     ('Compétences', 'application__skills'), ('Motivation', 'application__cover_letter'),
                     'rejection_reason', 'employee', 'created_at')
    can_create = can_delete = False
    extra_verbs = ('manage',)
    children = (Child(('recruitment', 'interviews'), 'candidacy', can_add=lambda c: c.is_open),
                Child(('recruitment', 'notes'), 'candidacy'),
                Child(('recruitment', 'offers'), 'candidacy', can_add=lambda c: c.stage == Stage.SELECTED),
                Child(('recruitment', 'stages'), 'candidacy'))
    actions = (
        Action('shortlist', 'Présélectionner', lambda o, u: services.advance(o, Stage.SHORTLISTED, u) and None,
               'update', lambda o: o.stage in (Stage.SUBMITTED, Stage.REVIEW), style='primary', icon='fa-star'),
        Action('select', 'Retenir', lambda o, u: services.advance(o, Stage.SELECTED, u) and None, 'manage',
               lambda o: o.stage in (Stage.INTERVIEWED, Stage.SHORTLISTED), style='primary', icon='fa-check'),
        Action('reject', 'Rejeter', services.reject, 'reject', lambda o: o.is_open,
               fields=lambda o: {
                   'reason': forms.CharField(label='Motif interne', max_length=255,
                                             help_text="N'est jamais envoyé au candidat."),
                   'feedback': forms.CharField(label='Message au candidat', required=False, widget=forms.Textarea,
                                               help_text="Facultatif, ajouté à l'e-mail de réponse.")},
               style='danger', icon='fa-xmark'),
        Action('reopen', 'Rouvrir', lambda o, u: services.advance(o, Stage.REVIEW, u) and None, 'manage',
               lambda o: o.stage in (Stage.REJECTED, Stage.WITHDRAWN), icon='fa-rotate-left'),
    )

    def move(self, obj, value, user):
        services.move_on_board(obj, value, user)


@register
class NoteResource(Base):
    model, slug, noun, icon = CandidateNote, 'notes', 'note', 'fa-note-sticky'
    list_display = ('body', 'candidacy', 'created_by', 'created_at')
    fields = ('candidacy', 'body')
    in_menu = False


@register
class StageResource(Base):
    model, slug, noun, icon = StageHistory, 'stages', 'application', 'fa-shoe-prints'
    list_display = ('to_stage', 'candidacy', 'from_stage', 'note', 'changed_by', 'created_at')
    can_create = can_update = can_delete = False
    in_menu = False


@register
class InterviewResource(Base):
    model, slug, noun, icon = Interview, 'interviews', 'interview', 'fa-comments'
    list_display = ('candidacy', 'scheduled_at', 'mode', 'interviewers', 'status')
    list_filter = ('status', 'mode')
    search_fields = ('candidacy__application__full_name',)
    select_related = ('candidacy__application',)
    date_field = calendar_field = 'scheduled_at'
    fields = ('candidacy', 'scheduled_at', 'duration_minutes', 'mode', 'location', 'interviewers')
    detail_fields = fields + ('status',)
    children = (Child(('recruitment', 'evaluations'), 'interview', can_add=lambda i: i.status != 'cancelled'),)
    actions = (
        Action('complete', 'Marquer comme réalisé', services.complete_interview, 'update',
               lambda i: i.status == 'scheduled', style='primary', icon='fa-check'),
        Action('cancel', 'Annuler', services.cancel_interview, 'update', lambda i: i.status == 'scheduled',
               style='danger', icon='fa-ban', confirm="L'entretien sera annulé."),
    )

    def scope(self, user, queryset):
        if user.allows('recruitment.manage_application'):
            return queryset
        return queryset.filter(Q(pk__in=Interview.objects.filter(interviewers=user).order_by().values('pk')))

    def before_save(self, obj, user, creating):
        if creating and obj.scheduled_at < timezone.now():
            raise ValidationError({'scheduled_at': "L'entretien doit être planifié dans le futur."})

    def after_save(self, obj, user, creating):
        services.interview_saved(obj, user, creating)
        if creating:
            services.invite_interviewers(obj, obj.interviewers.all())

    def is_locked(self, obj):
        return obj.status != 'scheduled'


@register
class EvaluationResource(Base):
    model, slug, noun, icon = InterviewEvaluation, 'evaluations', 'evaluation', 'fa-clipboard-check'
    list_display = ('interview', 'evaluator', ('Moyenne', 'average'), 'advice', 'created_at')
    list_filter = ('advice',)
    select_related = ('interview__candidacy__application', 'evaluator')
    fields = ('interview', 'technical', 'communication', 'motivation', 'advice', 'comments')
    in_menu = False

    def before_save(self, obj, user, creating):
        if creating:
            obj.evaluator = user
        elif obj.evaluator_id != user.pk:
            raise ValidationError("Seul l'auteur peut modifier son évaluation.")


@register
class OfferResource(Base):
    model, slug, noun, icon = JobOffer, 'offers', 'offer', 'fa-envelope-open-text'
    list_display = (('Candidat', 'candidacy__application__full_name'), 'position', 'contract_type', 'salary',
                    'currency', 'start_date', 'expires_on', 'status')
    list_filter = ('status', 'contract_type')
    select_related = ('candidacy__application', 'position')
    fields = ('candidacy', 'position', 'contract_type', 'start_date', 'end_date', 'salary', 'currency', 'expires_on',
              'terms')
    detail_fields = fields + ('status', 'approved_by', 'responded_at', 'response_note')
    sensitive = {'salary': 'recruitment.view_offer_salary'}
    actions = (
        Action('submit', 'Soumettre à approbation', services.submit_offer, 'update', lambda o: o.status == 'draft',
               style='primary', icon='fa-paper-plane'),
        Action('approve', 'Approuver', services.approve_offer, 'approve', lambda o: o.status == 'pending',
               style='primary', icon='fa-check'),
        Action('send', 'Envoyer au candidat', services.send_offer, 'update', lambda o: o.status == 'approved',
               style='primary', icon='fa-envelope', confirm='Un e-mail contenant le lien de réponse sera envoyé.'),
        Action('hire', "Créer l'employé", services.hire, 'hr.create_employee',
               lambda o: o.status == 'accepted' and not o.candidacy.employee_id, style='primary', icon='fa-user-plus'),
    )

    def is_locked(self, obj):
        return obj.status != 'draft'
