from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone

from apps.core.notifications import send_due_newsletters
from apps.core.notifications.email import email_backend_can_send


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
            from apps.website.models import Newsletter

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

        if not email_backend_can_send():
            raise CommandError(
                "L'envoi est désactivé: configurez le SMTP ou un EMAIL_BACKEND Django valide avant de lancer cette commande."
            )

        processed = send_due_newsletters(now=now)
        if not processed:
            self.stdout.write(self.style.WARNING('Aucune newsletter programmée à envoyer.'))
            return

        self.stdout.write(self.style.SUCCESS(f'{len(processed)} newsletter(s) traitée(s).'))
        for newsletter, sent_count in processed:
            self.stdout.write(
                f"- #{newsletter.pk} {newsletter.title}: {sent_count} email(s) envoyés, {newsletter.failed_count} échec(s)"
            )
