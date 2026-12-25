"""
Management command to export all database data from SQLite to a JSON fixture
suitable for importing into MySQL.

Usage:
    python manage.py export_for_mysql
    python manage.py export_for_mysql --output /path/to/fixture.json
"""
import os
import json
from django.core.management.base import BaseCommand
from django.core import serializers
from django.apps import apps


# Preferred route to MySQL: `copy_to_mysql`, which keeps identifiers and checks totals.
# Apps to export, in dependency order (no Django internals like sessions/auth groups)
APPS_TO_EXPORT = [
    'accounts',
    'services',
    'clients',
    'projects',
    'finance',
    'website',
    'internships',
    'dashboard',
    'core',
    'axes',
    'startups',
    'access', 'organization', 'notifications', 'hr', 'recruitment', 'accounting', 'work', 'products', 'subscriptions',
    'crm', 'intern_ops', 'training', 'communications', 'documents', 'api_management', 'reporting',
]


class Command(BaseCommand):
    help = 'Export all application data to a JSON fixture for MySQL migration'

    def add_arguments(self, parser):
        parser.add_argument(
            '--output',
            type=str,
            default='mysql_migration_fixture.json',
            help='Output file path (default: mysql_migration_fixture.json)',
        )
        parser.add_argument(
            '--indent',
            type=int,
            default=2,
            help='JSON indentation level (default: 2)',
        )

    def handle(self, *args, **options):
        output_path = options['output']
        indent = options['indent']

        all_objects = []
        total_count = 0

        self.stdout.write(self.style.WARNING('='*60))
        self.stdout.write(self.style.WARNING('  SQLite → MySQL Data Export'))
        self.stdout.write(self.style.WARNING('='*60))
        self.stdout.write('')

        # Collect all models from target apps
        target_models = []
        for app_label in APPS_TO_EXPORT:
            try:
                app_config = apps.get_app_config(app_label)
                for model in app_config.get_models():
                    target_models.append(model)
            except LookupError:
                self.stdout.write(self.style.WARNING(f'  Skipping unknown app: {app_label}'))

        # Serialize all objects
        self.stdout.write(f'Exporting {len(target_models)} models...\n')

        for model in target_models:
            try:
                queryset = model._default_manager.using('default').all()
                count = queryset.count()
                if count == 0:
                    continue

                serialized = serializers.serialize(
                    'json',
                    queryset,
                    use_natural_foreign_keys=True,
                    use_natural_primary_keys=True,
                )
                objects = json.loads(serialized)
                all_objects.extend(objects)
                total_count += count

                self.stdout.write(
                    f'  {model._meta.app_label}.{model.__name__}: {count} records'
                )
            except Exception as e:
                self.stdout.write(
                    self.style.ERROR(f'  ERROR {model.__name__}: {e}')
                )

        # Write to file
        with open(output_path, 'w', encoding='utf-8') as f:
            json.dump(all_objects, f, indent=indent, ensure_ascii=False)

        file_size = os.path.getsize(output_path)
        size_str = self._format_size(file_size)

        self.stdout.write('')
        self.stdout.write(self.style.SUCCESS('='*60))
        self.stdout.write(self.style.SUCCESS(f'  Export complete!'))
        self.stdout.write(self.style.SUCCESS(f'  Total records: {total_count}'))
        self.stdout.write(self.style.SUCCESS(f'  Output: {output_path}'))
        self.stdout.write(self.style.SUCCESS(f'  File size: {size_str}'))
        self.stdout.write(self.style.SUCCESS('='*60))
        self.stdout.write('')
        self.stdout.write('Next steps:')
        self.stdout.write(f'  1. Create MySQL database and user on your server')
        self.stdout.write(f'  2. Set DB_NAME, DB_USER, DB_PASSWORD in .env')
        self.stdout.write(f'  3. Run: python manage.py migrate --database=default')
        self.stdout.write(f'  4. Run: python manage.py loaddata {output_path}')
        self.stdout.write(f'  5. Copy media/ folder to your server')

    def _format_size(self, size_bytes):
        for unit in ['B', 'KB', 'MB', 'GB']:
            if size_bytes < 1024:
                return f'{size_bytes:.1f} {unit}'
            size_bytes /= 1024
        return f'{size_bytes:.1f} TB'
