"""Bring the records that existed before the ERP into its modules. Safe to repeat."""
from django.core.management.base import BaseCommand
from django.db import transaction

from apps.access.catalog import sync
from apps.accounting import documents
from apps.communications.models import ConsentRecord
from apps.crm.models import Lead
from apps.crm.services import lead_from_contact, lead_from_quote
from apps.products.models import Product
from apps.recruitment.models import Candidacy
from apps.recruitment.services import ensure_candidacy
from apps.website.models import Contact, JobApplication, NewsletterSubscription, Quote

CONTACT_STATUS = {'in_progress': 'contacted'}
QUOTE_STATUS = {'reviewing': 'contacted', 'sent': 'qualified', 'accepted': 'qualified'}
# Names given by CGA. The rest (stage, description, owner) is for the team to fill in.
PRODUCTS = [('b-shule', 'B-Shule', 'separate'), ('atlas', 'ATLAS', 'cga'), ('kansi', 'KANSI', 'cga')]


class Command(BaseCommand):
    help = 'Create candidacies, leads, consents, products and ledger entries for existing records. Changes no original record.'

    def add_arguments(self, parser):
        parser.add_argument('--dry-run', action='store_true', help='Show what would be created, then undo everything.')

    def handle(self, *args, **options):
        with transaction.atomic():
            permissions, grants = sync()
            self.line('permissions', permissions)
            self.line('role grants', grants)

            before = Candidacy.objects.count()
            for application in JobApplication.objects.filter(application_type='job'):
                ensure_candidacy(application)
            self.line('candidacies', Candidacy.objects.count() - before)

            before = Lead.objects.count()
            # Requests that are already closed stay in the site's history: they are no longer leads.
            for contact in Contact.objects.filter(status__in=['new', 'in_progress'], lead=None):
                self.keep_date(lead_from_contact(contact), contact, CONTACT_STATUS)
            for quote in Quote.objects.exclude(status__in=['rejected', 'expired']).filter(lead=None):
                self.keep_date(lead_from_quote(quote), quote, QUOTE_STATUS)
            self.line('leads', Lead.objects.count() - before)

            known = set(ConsentRecord.objects.values_list('email', flat=True))
            missing = [item for item in NewsletterSubscription.objects.all() if item.email not in known]
            for item in missing:
                record = ConsentRecord.objects.create(email=item.email, status=item.status, source='import')
                date = item.unsubscribed_at or item.confirmed_at or item.created_at
                ConsentRecord._base_manager.filter(pk=record.pk).update(created_at=date)
            self.line('consent records', len(missing))

            made = 0
            for slug, name, entity in PRODUCTS:
                made += Product.objects.get_or_create(slug=slug, defaults={
                    'name': name, 'legal_entity': entity, 'entity_name': name if entity == 'separate' else ''})[1]
            self.line('products', made)

            written, errors = documents.sync_all()
            self.line('ledger entries', written)
            for label, pk, error in errors:
                self.stderr.write(f'  {label} {pk}: {error}')
            gaps = documents.discrepancies()
            self.stdout.write(f'Ledger differences: {len(gaps)}')
            if options['dry_run']:
                transaction.set_rollback(True)
                self.stdout.write(self.style.WARNING('Dry run: nothing was saved.'))

    def line(self, label, count):
        self.stdout.write(f'{label}: {count} created')

    @staticmethod
    def keep_date(lead, source, statuses):
        Lead.objects.filter(pk=lead.pk).update(created_at=source.created_at, status=statuses.get(source.status, 'new'))
