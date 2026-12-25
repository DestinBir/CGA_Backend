from django.core.management.base import BaseCommand

from apps.access.catalog import sync


class Command(BaseCommand):
    help = 'Crée les permissions et rôles système manquants (sans modifier les réglages existants).'

    def handle(self, *args, **options):
        created, granted = sync()
        self.stdout.write(self.style.SUCCESS(f'{created} permission(s) créée(s), {granted} attribution(s) par défaut.'))
