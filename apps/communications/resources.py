from django import forms

from apps.erp.resource import Action, Child, Resource, register, register_module
from apps.website.models import Newsletter, NewsletterLog, NewsletterSubscription

from . import services
from .models import Audience, ConsentRecord, MessageTemplate, Suppression

register_module('communications', 'Communication', 'fa-bullhorn', 65)
EDITABLE = lambda n: n.status in ('draft', 'failed')


class Base(Resource):
    module = 'communications'


class AudienceForm(forms.ModelForm):
    sources = forms.MultipleChoiceField(label='Origines incluses', choices=NewsletterSubscription.SOURCE_CHOICES, required=False, widget=forms.CheckboxSelectMultiple,
                                        help_text='Les abonnés de ces origines rejoignent le groupe automatiquement.')

    class Meta:
        model = Audience
        fields = ('name', 'description', 'subscribed_after', 'sources', 'members')


@register
class CampaignResource(Base):
    model, slug, noun, icon = Newsletter, 'campaigns', 'campaign', 'fa-envelope-open-text'
    list_display = ('title', 'status', 'recipient_count', 'sent_count', 'failed_count', 'bounced_count', 'scheduled_at', 'sent_at')
    list_filter = ('status',)
    search_fields = ('title', 'subject')
    date_field = calendar_field = 'scheduled_at'
    fields = ('title', 'subject', 'content_html')
    detail_fields = ('title', 'subject', 'status', ('Destinataires actuels', lambda n: services.recipients(n).count()),
                     ('Groupes', lambda n: ', '.join(map(str, n.target.audiences.all())) if hasattr(n, 'target') else 'Tous les abonnés actifs'),
                     'sent_count', 'failed_count', 'bounced_count', 'unsubscribed_count', 'scheduled_at', 'sent_at', 'content_html')
    children = (Child(('communications', 'deliveries'), 'newsletter'),)
    extra_verbs = ('approve',)
    actions = (
        Action('target', 'Choisir les groupes', services.set_target, 'update', EDITABLE, icon='fa-users-viewfinder',
               fields=lambda n: {'audiences': forms.ModelMultipleChoiceField(Audience.objects.all(), label='Groupes', required=False, widget=forms.CheckboxSelectMultiple,
                                 initial=list(n.target.audiences.values_list('pk', flat=True)) if hasattr(n, 'target') else [], help_text='Aucun groupe : tous les abonnés actifs.')}),
        Action('template', 'Appliquer un modèle', services.use_template, 'update', EDITABLE, icon='fa-swatchbook',
               fields=lambda n: {'template': forms.ModelChoiceField(MessageTemplate.objects.all(), label='Modèle')}),
        Action('test', "M'envoyer un test", services.send_test, 'update', icon='fa-vial'),
        Action('schedule', 'Programmer', services.schedule, 'approve', EDITABLE, icon='fa-clock', fields=lambda n: {'scheduled_at': forms.DateTimeField(label='Date et heure')}),
        Action('unschedule', 'Déprogrammer', services.unschedule, 'approve', lambda n: n.status == 'scheduled', icon='fa-clock-rotate-left'),
        Action('send', 'Envoyer maintenant', services.send_now, 'approve', EDITABLE, style='primary', icon='fa-paper-plane',
               fields=lambda n: {'confirmation': forms.IntegerField(label='Nombre de destinataires', min_value=1,
                                 help_text=f'{services.recipients(n).count()} personne(s) recevront ce message. Saisissez ce nombre pour confirmer.')}),
    )

    def is_locked(self, obj):
        return not EDITABLE(obj)


@register
class AudienceResource(Base):
    model, slug, noun, icon = Audience, 'audiences', 'audience', 'fa-users-viewfinder'
    form_class = AudienceForm
    list_display = ('name', 'description', ('Abonnés', 'size'))
    search_fields = ('name',)
    detail_fields = ('name', 'description', 'subscribed_after', ('Abonnés actifs', 'size'))


@register
class SubscriberResource(Base):
    model, slug, noun, icon = NewsletterSubscription, 'subscribers', 'subscriber', 'fa-user-check'
    list_display = ('email', 'name', 'source', 'status', 'subscribed_at', 'unsubscribed_at')
    list_filter = ('status', 'source')
    search_fields = ('email', 'name')
    date_field = 'subscribed_at'
    detail_fields = ('email', 'name', 'phone', 'source', 'status', 'subscribed_at', 'confirmed_at', 'unsubscribed_at')
    can_create = can_update = can_delete = False
    help_text = 'Une personne s’abonne elle-même et confirme par e-mail : son consentement ne se saisit pas à sa place.'


@register
class TemplateResource(Base):
    model, slug, noun, icon = MessageTemplate, 'templates', 'template', 'fa-swatchbook'
    list_display = ('name', 'subject')
    search_fields = ('name', 'subject')
    fields = ('name', 'subject', 'content_html')


@register
class DeliveryResource(Base):
    model, slug, noun, icon = NewsletterLog, 'deliveries', 'delivery', 'fa-truck-fast'
    list_display = ('sent_at', 'newsletter', 'email', 'status', 'error_message')
    list_filter = ('status', 'newsletter')
    search_fields = ('email',)
    select_related = ('newsletter',)
    date_field = 'sent_at'
    detail_fields = list_display
    can_create = can_update = can_delete = False


@register
class SuppressionResource(Base):
    model, slug, noun, icon = Suppression, 'suppressions', 'suppression', 'fa-user-slash'
    list_display = ('email', 'reason', 'detail', 'created_at')
    list_filter = ('reason',)
    search_fields = ('email',)
    fields = ('email', 'reason', 'detail')


@register
class ConsentResource(Base):
    model, slug, noun, icon = ConsentRecord, 'consents', 'consent', 'fa-file-shield'
    list_display = ('created_at', 'email', 'status', 'source', 'ip_address')
    search_fields = ('email',)
    date_field = 'created_at'
    detail_fields = list_display
    can_create = can_update = can_delete = False
