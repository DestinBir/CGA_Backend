from django.core.management.base import BaseCommand, CommandError
from django.conf import settings
from django.utils import timezone

from core.notifications import send_due_newsletters


class Command(BaseCommand):
    help = "Envoie toutes les newsletters programmées arrivées à échéance."

    def add_arguments(self, parser):
        parser.add_argument(
            '--dry-run',
            action='store_true',
            help="Liste les newsletters à envoyer sans déclencher l'envoi.",
        )

    def handle(self, *args, **options):
        now = timezone.now()
        if options['dry_run']:
            from website.models import Newsletter

            due_newsletters = Newsletter.objects.filter(
                status='scheduled',
                scheduled_at__isnull=False,
                scheduled_at__lte=now,
            ).order_by('scheduled_at', 'created_at')

            if not due_newsletters.exists():
                self.stdout.write(self.style.WARNING('Aucune newsletter programmée à envoyer.'))
                return

            self.stdout.write('Newsletters prêtes à être envoyées:')
            for newsletter in due_newsletters:
                self.stdout.write(
                    f"- #{newsletter.pk} {newsletter.title} ({newsletter.scheduled_at:%Y-%m-%d %H:%M})"
                )
            return

        if settings.EMAIL_BACKEND == 'django.core.mail.backends.console.EmailBackend':
            raise CommandError(
                "L'envoi réel est désactivé: configurez EMAIL_HOST_PASSWORD ou EMAIL_BACKEND avant de lancer cette commande."
            )

        processed = send_due_newsletters(now=now)
        if not processed:
            self.stdout.write(self.style.WARNING('Aucune newsletter programmée à envoyer.'))
            return

        self.stdout.write(self.style.SUCCESS(f'{len(processed)} newsletter(s) envoyée(s).'))
        for newsletter, sent_count in processed:
            self.stdout.write(
                f"- #{newsletter.pk} {newsletter.title}: {sent_count} email(s) envoyés, {newsletter.failed_count} échec(s)"
            )
