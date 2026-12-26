from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from apps.notifications.webpush import new_private_key


class Command(BaseCommand):
    help = 'Créer la clé des notifications push : à afficher, ou à ajouter au fichier .env avec --write.'

    def add_arguments(self, parser):
        parser.add_argument('--write', action='store_true', help='Ajouter la clé à .env au lieu de l’afficher.')

    def handle(self, *args, write=False, **options):
        path = settings.BASE_DIR / '.env'
        text = path.read_text() if path.exists() else ''
        if settings.WEBPUSH_PRIVATE_KEY or any(
            line.partition('=')[0].strip() == 'WEBPUSH_PRIVATE_KEY' and line.partition('=')[2].strip()
            for line in text.splitlines()
        ):
            raise CommandError('Une clé existe déjà. En changer obligerait chaque personne à réactiver ses appareils.')
        line = f'WEBPUSH_PRIVATE_KEY={new_private_key()}'
        if not write:
            self.stdout.write(line)
            return
        fresh = not path.exists()
        with path.open('a') as file:
            file.write(('\n' if text and not text.endswith('\n') else '') + line + '\n')
        if fresh:
            path.chmod(0o600)
        self.stdout.write(self.style.SUCCESS('Clé ajoutée à .env. Redémarrez l’application.'))
