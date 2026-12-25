"""
Management command to generate invoices in bulk
"""

from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone
from datetime import timedelta
from apps.finance.models import Invoice
from apps.finance.pdf_generator import BulkPDFGenerator
from apps.finance.services import InvoiceService
from django.conf import settings
import os


class Command(BaseCommand):
    help = 'Generate PDF invoices in bulk and optionally save them to disk'
    
    def add_arguments(self, parser):
        parser.add_argument(
            '--days',
            type=int,
            default=7,
            help='Generate PDFs for invoices created in the last N days (default: 7)',
        )
        
        parser.add_argument(
            '--status',
            type=str,
            default='ISSUED',
            help='Filter invoices by status (default: ISSUED)',
        )
        
        parser.add_argument(
            '--output-dir',
            type=str,
            default=None,
            help='Save generated PDFs to specified directory',
        )
        
        parser.add_argument(
            '--client-id',
            type=int,
            default=None,
            help='Generate PDFs only for specific client ID',
        )
    
    def handle(self, *args, **options):
        # Get invoices to process
        start_date = timezone.now() - timedelta(days=options['days'])
        
        query = Invoice.objects.filter(
            issue_date__gte=start_date,
            status=options['status']
        )
        
        if options['client_id']:
            query = query.filter(client_id=options['client_id'])
        
        invoices = list(query)
        
        if not invoices:
            self.stdout.write(self.style.WARNING(f'No invoices found matching criteria'))
            return
        
        self.stdout.write(f'Found {len(invoices)} invoices to process')
        
        # Generate PDFs
        generator = BulkPDFGenerator()
        results = generator.generate_invoice_batch(invoices, options['output_dir'])
        
        # Count successes and failures
        success_count = sum(1 for r in results.values() if r['success'])
        failure_count = len(results) - success_count
        
        # Output results
        self.stdout.write(self.style.SUCCESS(f'\n✓ Successfully generated {success_count} PDFs'))
        
        if failure_count > 0:
            self.stdout.write(self.style.ERROR(f'✗ Failed to generate {failure_count} PDFs'))
        
        # Display details if verbose
        if options['verbosity'] >= 2:
            self.stdout.write('\nDetails:')
            for invoice_id, result in results.items():
                if result['success']:
                    self.stdout.write(self.style.SUCCESS(f"  ✓ Invoice {invoice_id}: {result['filename']}"))
                else:
                    self.stdout.write(self.style.ERROR(f"  ✗ Invoice {invoice_id}: {result['error']}"))
