from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone

from apps.core.notifications import send_team_report, send_due_newsletters
from apps.core.notifications.email import email_delivery_is_configured


class Command(BaseCommand):
    help = "Envoie les newsletters programmées et les rapports d'équipe quotidiens ou hebdomadaires."

    def add_arguments(self, parser):
        parser.add_argument(
            '--newsletters-only',
            action='store_true',
            help="N'envoie que les newsletters programmées.",
        )
        parser.add_argument(
            '--report-only',
            action='store_true',
            help="N'envoie que le rapport d'équipe.",
        )
        parser.add_argument(
            '--report-kind',
            choices=['daily', 'weekly'],
            default='daily',
            help="Type de rapport d'équipe à envoyer.",
        )
        parser.add_argument(
            '--dry-run',
            action='store_true',
            help="Affiche les éléments traités sans envoyer d'email.",
        )

    def handle(self, *args, **options):
        now = timezone.now()

        if options['newsletters_only'] and options['report_only']:
            raise CommandError('Choisissez soit --newsletters-only soit --report-only, pas les deux.')

        if options['dry_run']:
            self.stdout.write(self.style.WARNING(f'Prévisualisation du rapport {options["report_kind"]} pour {now:%Y-%m-%d %H:%M}.'))
            if not options['report_only']:
                from apps.website.models import Newsletter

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
                from apps.core.notifications.email import collect_team_report_data, get_core_team_recipients

                digest = collect_team_report_data(report_type=options['report_kind'], now=now)
                recipients = get_core_team_recipients()
                self.stdout.write(f'Core team destinataires: {recipients.count()}')
                self.stdout.write(f'Sections d\'activité: {len(digest["sections"])}')
            return

        if not email_delivery_is_configured():
            raise CommandError(
                "L'envoi réel est désactivé: configurez le SMTP dans les paramètres du site avant de lancer cette commande."
            )

        if options['report_only']:
            history, sent_count = send_team_report(report_type=options['report_kind'], now=now)
            self.stdout.write(
                self.style.SUCCESS(
                    f"Rapport {options['report_kind']} envoyé: {sent_count} destinataire(s), historique #{history.pk}"
                )
            )
            return

        if options['newsletters_only']:
            newsletters_processed = send_due_newsletters(now=now)
            self.stdout.write(self.style.SUCCESS(f"Newsletters programmées traitées: {len(newsletters_processed)}"))
            for newsletter, sent_count in newsletters_processed:
                self.stdout.write(
                    f"- #{newsletter.pk} {newsletter.title}: {sent_count} email(s) envoyés, {newsletter.failed_count} échec(s)"
                )
            return

        history, report_sent = send_team_report(report_type=options['report_kind'], now=now)
        newsletters_processed = send_due_newsletters(now=now)

        self.stdout.write(self.style.SUCCESS(f'Rapport {options["report_kind"]} envoyé.'))
        self.stdout.write(self.style.SUCCESS(f'Newsletters programmées traitées: {len(newsletters_processed)}'))
        self.stdout.write(self.style.SUCCESS(f'Rapport envoyé à: {report_sent} destinataire(s). Historique #{history.pk}'))

        for newsletter, sent_count in newsletters_processed:
            self.stdout.write(
                f"- #{newsletter.pk} {newsletter.title}: {sent_count} email(s) envoyés, {newsletter.failed_count} échec(s)"
            )