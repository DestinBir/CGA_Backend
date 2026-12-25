"""
Management command to automatically mark overdue invoices.

Finds all invoices with status SENT that are past their due date
and transitions them to OVERDUE status.
"""

from django.core.management.base import BaseCommand
from django.utils import timezone
from apps.core.status import InvoiceStatus
from apps.finance.models import Invoice


class Command(BaseCommand):
    help = 'Marque automatiquement les factures en retard comme OVERDUE'

    def add_arguments(self, parser):
        parser.add_argument(
            '--dry-run',
            action='store_true',
            help='Affiche les factures qui seraient mises à jour sans les modifier',
        )

    def handle(self, *args, **options):
        today = timezone.now().date()
        dry_run = options['dry_run']

        overdue_invoices = Invoice.objects.filter(
            status=InvoiceStatus.SENT,
            due_date__lt=today,
        )

        count = overdue_invoices.count()

        if count == 0:
            self.stdout.write(self.style.SUCCESS('Aucune facture en retard trouvée.'))
            return

        if dry_run:
            self.stdout.write(self.style.WARNING(
                f'DRY RUN: {count} facture(s) seraient marquées comme OVERDUE:'
            ))
            for invoice in overdue_invoices:
                days_overdue = (today - invoice.due_date).days
                self.stdout.write(
                    f'  - {invoice.invoice_number} | {invoice.client.name} | '
                    f'{invoice.total_amount} USD | {days_overdue} jour(s) de retard'
                )
        else:
            overdue_invoices.update(status=InvoiceStatus.OVERDUE)
            self.stdout.write(self.style.SUCCESS(
                f'{count} facture(s) marquée(s) comme OVERDUE avec succès.'
            ))
            for invoice in overdue_invoices:
                days_overdue = (today - invoice.due_date).days
                self.stdout.write(
                    f'  - {invoice.invoice_number} | {invoice.client.name} | '
                    f'{invoice.total_amount} USD | {days_overdue} jour(s) de retard'
                )
