import json
import pathlib

from django.core.management.base import BaseCommand, CommandError

from apps.erp.integrity import compare, snapshot


class Command(BaseCommand):
    help = 'Save the row counts and totals of every table, or compare the database with a saved file.'

    def add_arguments(self, parser):
        group = parser.add_mutually_exclusive_group(required=True)
        group.add_argument('--save', metavar='FILE')
        group.add_argument('--compare', metavar='FILE')

    def handle(self, *args, **options):
        now = snapshot()
        if options['save']:
            pathlib.Path(options['save']).write_text(json.dumps(now, indent=1))
            self.stdout.write(self.style.SUCCESS(f"{len(now)} tables, {sum(t['rows'] for t in now.values())} rows recorded."))
            return
        problems, grown = compare(json.loads(pathlib.Path(options['compare']).read_text()), now)
        for line in grown:
            self.stdout.write(f'+ {line}')
        for line in problems:
            self.stderr.write(f'! {line}')
        if problems:
            raise CommandError(f'{len(problems)} difference(s).')
        self.stdout.write(self.style.SUCCESS('Nothing was lost or altered.'))
