"""
Management command to generate proformas in bulk
"""

from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone
from datetime import timedelta
from apps.finance.models import Proforma
from apps.finance.pdf_generator import BulkPDFGenerator
from django.conf import settings


class Command(BaseCommand):
    help = 'Generate PDF proformas in bulk and optionally save them to disk'
    
    def add_arguments(self, parser):
        parser.add_argument(
            '--days',
            type=int,
            default=7,
            help='Generate PDFs for proformas created in the last N days (default: 7)',
        )
        
        parser.add_argument(
            '--status',
            type=str,
            default='ISSUED',
            help='Filter proformas by status (default: ISSUED)',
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
        
        parser.add_argument(
            '--not-converted',
            action='store_true',
            help='Only generate PDFs for proformas not converted to invoices yet',
        )
    
    def handle(self, *args, **options):
        # Get proformas to process
        start_date = timezone.now() - timedelta(days=options['days'])
        
        query = Proforma.objects.filter(
            issue_date__gte=start_date,
            status=options['status']
        )
        
        if options['client_id']:
            query = query.filter(client_id=options['client_id'])
        
        if options['not_converted']:
            query = query.filter(converted_to_invoice__isnull=True)
        
        proformas = list(query)
        
        if not proformas:
            self.stdout.write(self.style.WARNING(f'No proformas found matching criteria'))
            return
        
        self.stdout.write(f'Found {len(proformas)} proformas to process')
        
        # Generate PDFs
        generator = BulkPDFGenerator()
        results = generator.generate_proforma_batch(proformas, options['output_dir'])
        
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
            for proforma_id, result in results.items():
                if result['success']:
                    self.stdout.write(self.style.SUCCESS(f"  ✓ Proforma {proforma_id}: {result['filename']}"))
                else:
                    self.stdout.write(self.style.ERROR(f"  ✗ Proforma {proforma_id}: {result['error']}"))
