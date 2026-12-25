"""Copy a migrated SQLite file into the configured MySQL/MariaDB database, row for row."""
import decimal
import pathlib

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import connection, connections, models, transaction

from apps.erp.integrity import compare, snapshot, tables

BATCH = 500


def in_use(source_usernames):
    """What shows that the target is a working database. A freshly migrated one returns nothing."""
    from apps.accounts.models import User
    from apps.accounting.models import JournalEntry
    from apps.clients.models import Client
    from apps.finance.models import Expense, Invoice, Payment
    from apps.projects.models import Project
    from apps.website.models import Contact, JobApplication, Quote

    used = [str(model._meta.verbose_name_plural)
            for model in (Client, Project, Invoice, Payment, Expense, JournalEntry, Contact, Quote, JobApplication)
            if model.objects.exists()]
    # The migrations create the core team accounts, so users alone do not prove the target is in use.
    return used + [f'user {name}' for name in User.objects.values_list('username', flat=True) if name not in source_usernames]


class Command(BaseCommand):
    help = 'Copy every row, with its identifiers and dates, from SQLite to an EMPTY, freshly migrated MySQL database.'

    def add_arguments(self, parser):
        parser.add_argument('source', help='SQLite file, already migrated with this version of the code')
        parser.add_argument('--replace-setup-rows', action='store_true',
                            help='Required: the rows written by the migrations themselves are replaced by the source rows.')

    def handle(self, *args, **options):
        source = pathlib.Path(options['source'])
        if connection.vendor != 'mysql':
            raise CommandError('Set DB_ENGINE=mysql and the DB_* variables: the target must be MySQL or MariaDB.')
        if not source.is_file():
            raise CommandError(f'{source} does not exist.')
        connections.databases['copy_source'] = {**connections.databases['default'], 'ENGINE': 'django.db.backends.sqlite3',
                                                'NAME': str(source.resolve()), 'OPTIONS': {}, 'CONN_HEALTH_CHECKS': False}
        self.guard(options)
        names = tables()
        missing = set(names) - set(tables('copy_source'))
        if missing:
            raise CommandError(f"Migrate the SQLite copy first; it has no {', '.join(sorted(missing))}.")
        with transaction.atomic(), connection.constraint_checks_disabled():
            with connection.cursor() as target:
                for name in names:
                    target.execute(f'DELETE FROM {connection.ops.quote_name(name)}')
                for name, model in names.items():
                    self.copy(name, model, target)
            connection.check_constraints()
            problems, grown = compare(snapshot('copy_source'), snapshot())
            if problems or grown:
                raise CommandError('Nothing was kept. ' + '; '.join(problems + grown))
        self.stdout.write(self.style.SUCCESS('Copy complete: every table has the same rows and totals.'))

    def guard(self, options):
        from apps.accounts.models import User

        used = in_use(set(User.objects.using('copy_source').values_list('username', flat=True)))
        if used:
            raise CommandError(f"The target already holds real data ({', '.join(used)}). Nothing was changed.")
        if not options['replace_setup_rows']:
            raise CommandError(f"Add --replace-setup-rows to confirm that {settings.DATABASES['default']['NAME']} is a new database.")

    def copy(self, name, model, target):
        fields = model._meta.local_concrete_fields
        columns = [field.column for field in fields]
        listed = ', '.join(f'"{column}"' for column in columns)
        with connections['copy_source'].cursor() as cursor:
            cursor.execute(f'SELECT {listed} FROM "{name}"')
            quote = connection.ops.quote_name
            insert = (f"INSERT INTO {quote(name)} ({', '.join(quote(c) for c in columns)}) "
                      f"VALUES ({', '.join(['%s'] * len(columns))})")
            total = 0
            while rows := cursor.fetchmany(BATCH):
                target.executemany(insert, [[self.value(f, v) for f, v in zip(fields, row)] for row in rows])
                total += len(rows)
        if total:
            self.stdout.write(f'{name}: {total}')

    @staticmethod
    def value(field, value):
        if value is not None and isinstance(field, models.DecimalField):
            return decimal.Decimal(str(value)).quantize(decimal.Decimal(1).scaleb(-field.decimal_places))
        return value
