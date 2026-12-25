from django import forms

from apps.erp.resource import Action, Child, Resource, register, register_module

from . import services
from .models import Environment, Maintenance, Product, Release

register_module('products', 'Produits logiciels', 'fa-cubes', 50)


class Base(Resource):
    module = 'products'


@register
class ProductResource(Base):
    model, slug, noun, icon = Product, 'products', 'product', 'fa-cube'
    list_display = ('name', 'lifecycle', ('Porté par', 'entity_label'), 'owner', 'tech_lead', ('Version', 'current_version'))
    list_filter = ('lifecycle', 'legal_entity')
    search_fields = ('name', 'tagline')
    select_related = ('owner', 'tech_lead')
    board_field = 'lifecycle'
    fields = ('name', 'slug', 'tagline', 'lifecycle', 'legal_entity', 'entity_name', 'startup', 'owner', 'tech_lead',
              'project', 'website', 'repository_url', 'launched_on', 'logo', 'is_public', 'description')
    sensitive = {'repository_url': 'products.view_technical'}
    children = (Child(('products', 'releases'), 'product'), Child(('products', 'environments'), 'product'),
                Child(('products', 'maintenance'), 'product'), Child(('subscriptions', 'plans'), 'product'),
                Child(('api_management', 'clients'), 'product'))


@register
class ReleaseResource(Base):
    model, slug, noun, icon = Release, 'releases', 'release', 'fa-code-branch'
    list_display = ('version', 'product', 'title', 'status', 'planned_for', 'released_at')
    list_filter = ('product', 'status')
    search_fields = ('version', 'title', 'product__name')
    select_related = ('product',)
    calendar_field = 'planned_for'
    fields = ('product', 'version', 'title', 'planned_for', 'notes')
    detail_fields = ('product', 'version', 'title', 'status', 'planned_for', 'released_at', 'released_by', 'notes')
    actions = (Action('test', 'Mettre en test', services.start_testing, 'update', lambda r: r.status == 'planned', icon='fa-vial'),
               Action('publish', 'Publier', services.publish_release, 'publish', lambda r: r.status in ('planned', 'testing'),
                      style='primary', icon='fa-rocket', confirm="La version deviendra celle de l'environnement de production."),
               Action('withdraw', 'Retirer', services.withdraw_release, 'publish', lambda r: r.status == 'released',
                      fields=lambda r: {'reason': forms.CharField(label='Motif', max_length=255)}, style='danger', icon='fa-rotate-left'))

    def is_locked(self, obj):
        return obj.status in ('released', 'withdrawn')


@register
class EnvironmentResource(Base):
    model, slug, noun, icon = Environment, 'environments', 'environment', 'fa-server'
    list_display = ('product', 'kind', 'url', 'release', 'health', 'checked_at')
    list_filter = ('product', 'kind', 'health')
    select_related = ('product', 'release')
    fields = ('product', 'kind', 'url', 'hosting', 'release', 'notes')
    detail_fields = (*fields[:-1], 'health', 'checked_at', 'notes')
    actions = (Action('check', "Vérifier l'état", services.check_environment, 'update', lambda e: bool(e.url), icon='fa-heart-pulse'),)


@register
class MaintenanceResource(Base):
    model, slug, noun, icon = Maintenance, 'maintenance', 'maintenance', 'fa-screwdriver-wrench'
    list_display = ('title', 'product', 'kind', 'status', 'starts_at', 'ends_at', 'responsible')
    list_filter = ('product', 'kind', 'status')
    search_fields = ('title', 'product__name')
    select_related = ('product', 'responsible')
    date_field = calendar_field = 'starts_at'
    board_field = 'status'
    fields = ('product', 'environment', 'kind', 'title', 'status', 'starts_at', 'ends_at', 'responsible', 'description')
