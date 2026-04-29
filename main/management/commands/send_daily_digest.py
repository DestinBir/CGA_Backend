from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone

from core.notifications import send_daily_team_digest
from core.notifications.email import email_delivery_is_configured


class Command(BaseCommand):
    help = "Envoie les newsletters programmées et le rappel quotidien du core team."

    def add_arguments(self, parser):
        parser.add_argument(
            '--newsletters-only',
            action='store_true',
            help="N'envoie que les newsletters programmées.",
        )
        parser.add_argument(
            '--reminders-only',
            action='store_true',
            help="N'envoie que le rappel quotidien du core team.",
        )
        parser.add_argument(
            '--dry-run',
            action='store_true',
            help="Affiche les éléments traités sans envoyer d'email.",
        )

    def handle(self, *args, **options):
        now = timezone.now()

        if options['newsletters_only'] and options['reminders_only']:
            raise CommandError('Choisissez soit --newsletters-only soit --reminders-only, pas les deux.')

        if options['dry_run']:
            self.stdout.write(self.style.WARNING(f'Prévisualisation du digest quotidien pour {now:%Y-%m-%d %H:%M}.'))
            if not options['reminders_only']:
                from website.models import Newsletter

                due_newsletters = Newsletter.objects.filter(
                    status='scheduled',
                    scheduled_at__isnull=False,
                    scheduled_at__lte=now,
                ).order_by('scheduled_at', 'created_at')

                self.stdout.write(f'Newsletters programmées à traiter: {due_newsletters.count()}')
                for newsletter in due_newsletters:
                    self.stdout.write(
                        f"- #{newsletter.pk} {newsletter.title} ({newsletter.scheduled_at:%Y-%m-%d %H:%M})"
                    )
            if not options['newsletters_only']:
                from core.notifications.email import collect_daily_team_activities, get_core_team_recipients

                digest = collect_daily_team_activities(now=now)
                recipients = get_core_team_recipients()
                self.stdout.write(f'Core team destinataires: {recipients.count()}')
                self.stdout.write(f'Sections d\'activité: {len(digest["sections"])}')
            return

        if not email_delivery_is_configured():
            raise CommandError(
                "L'envoi réel est désactivé: configurez le SMTP dans les paramètres du site avant de lancer cette commande."
            )

        result = {}
        if options['reminders_only']:
            from core.notifications import send_core_team_daily_reminders

            result['reminders_sent'] = send_core_team_daily_reminders(now=now)
            self.stdout.write(self.style.SUCCESS(f"Rappels quotidiens envoyés: {result['reminders_sent']}"))
            return

        if options['newsletters_only']:
            from core.notifications import send_due_newsletters

            newsletters_processed = send_due_newsletters(now=now)
            result['newsletters_processed'] = newsletters_processed
            self.stdout.write(self.style.SUCCESS(f"Newsletters programmées traitées: {len(newsletters_processed)}"))
            for newsletter, sent_count in newsletters_processed:
                self.stdout.write(
                    f"- #{newsletter.pk} {newsletter.title}: {sent_count} email(s) envoyés, {newsletter.failed_count} échec(s)"
                )
            return

        result = send_daily_team_digest(now=now)
        newsletters_processed = result['newsletters_processed']
        reminders_sent = result['reminders_sent']

        self.stdout.write(self.style.SUCCESS('Digest quotidien envoyé.'))
        self.stdout.write(self.style.SUCCESS(f'Newsletters programmées traitées: {len(newsletters_processed)}'))
        self.stdout.write(self.style.SUCCESS(f'Rappels quotidiens envoyés: {reminders_sent}'))

        for newsletter, sent_count in newsletters_processed:
            self.stdout.write(
                f"- #{newsletter.pk} {newsletter.title}: {sent_count} email(s) envoyés, {newsletter.failed_count} échec(s)"
            )