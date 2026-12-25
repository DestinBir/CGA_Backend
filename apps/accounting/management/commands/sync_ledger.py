from django.core.management.base import BaseCommand, CommandError

from apps.accounting import documents


class Command(BaseCommand):
    help = 'Post missing finance documents to the ledger, then verify. Safe to repeat.'

    def add_arguments(self, parser):
        parser.add_argument('--check', action='store_true', help='Only report differences, write nothing.')

    def handle(self, *args, **options):
        if not options['check']:
            written, errors = documents.sync_all()
            self.stdout.write(f'{written} entries written.')
            for label, pk, error in errors:
                self.stderr.write(f'{label} {pk}: {error}')
        gaps = documents.discrepancies()
        for document, why in gaps:
            self.stdout.write(f'- {document._meta.label} {document.pk}: {why}')
        if gaps:
            raise CommandError(f'{len(gaps)} document(s) differ from the ledger.')
        self.stdout.write(self.style.SUCCESS('Every document matches the ledger.'))
