"""Save the database and the uploaded files, check the copy, then drop the oldest ones."""
import contextlib
import gzip
import os
import pathlib
import shutil
import sqlite3
import subprocess
import tarfile
import tempfile

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import connection
from django.utils import timezone


class Command(BaseCommand):
    help = 'Write database and media archives into a folder that the web server does not publish.'

    def add_arguments(self, parser):
        parser.add_argument('folder', help='Destination, outside static/ and media/')
        parser.add_argument('--keep', type=int, default=14, help='Number of backups to keep (default 14)')
        parser.add_argument('--no-media', action='store_true', help='Database only')

    def handle(self, *args, **options):
        folder = pathlib.Path(options['folder']).resolve()
        published = [pathlib.Path(p).resolve() for p in (settings.MEDIA_ROOT, settings.STATIC_ROOT, settings.BASE_DIR / 'static')]
        if any(folder == p or p in folder.parents for p in published):
            raise CommandError('This folder is served to visitors. Choose another one.')
        if options['keep'] < 1:
            raise CommandError('--keep must be at least 1.')
        folder.mkdir(parents=True, exist_ok=True)
        stamp = timezone.localtime().strftime('%Y%m%d-%H%M%S')
        os.umask(0o077)      # backups hold salaries and password hashes
        suffix = 'sqlite3.gz' if connection.vendor == 'sqlite' else 'sql.gz'
        made = [self.write(folder / f'db-{stamp}.{suffix}', self.sqlite if connection.vendor == 'sqlite' else self.mysql)]
        if not options['no_media'] and pathlib.Path(settings.MEDIA_ROOT).is_dir():
            made.append(self.write(folder / f'media-{stamp}.tar.gz', self.media))
        for pattern in ('db-*.gz', 'media-*.tar.gz'):
            for old in sorted(folder.glob(pattern))[:-options['keep']]:
                old.unlink()
        for path in made:
            self.stdout.write(self.style.SUCCESS(f'{path} ({path.stat().st_size / 1024:.0f} KB)'))

    @staticmethod
    def write(path, produce):
        """A backup appears under its final name only once it is complete."""
        partial = path.with_name(path.name + '.partial')
        try:
            produce(partial)
            partial.rename(path)
        finally:
            partial.unlink(missing_ok=True)
        return path

    @staticmethod
    def sqlite(path):
        with tempfile.TemporaryDirectory(dir=path.parent) as work:
            copy = pathlib.Path(work) / 'copy.sqlite3'
            # A separate connection sees committed data only, and gives up after 30 s instead of waiting for ever.
            with contextlib.closing(sqlite3.connect(connection.settings_dict['NAME'], timeout=30)) as source:
                source.execute('VACUUM INTO ?', [str(copy)])
            with contextlib.closing(sqlite3.connect(copy)) as target:
                if target.execute('PRAGMA integrity_check').fetchone()[0] != 'ok':
                    raise CommandError('The copy failed its integrity check.')
            with open(copy, 'rb') as source, gzip.open(path, 'wb') as archive:
                shutil.copyfileobj(source, archive)

    @staticmethod
    def mysql(path):
        program = shutil.which('mariadb-dump') or shutil.which('mysqldump')
        if not program:
            raise CommandError('Install mysqldump (package mariadb-client).')
        db = connection.settings_dict
        quoted = db['PASSWORD'].replace('\\', '\\\\').replace('"', '\\"')
        with tempfile.TemporaryDirectory() as work:
            # In a private file, because a command line is visible to every account of the server.
            access = pathlib.Path(work) / 'access.cnf'
            access.write_text(f'[client]\nhost="{db["HOST"]}"\nport={db["PORT"]}\nuser="{db["USER"]}"\npassword="{quoted}"\n'
                              # Recent clients refuse a server without TLS. Like the application's own connection, use it if offered.
                              'loose-ssl-verify-server-cert=0\n')
            errors = pathlib.Path(work) / 'errors'
            tail = b''
            with gzip.open(path, 'wb') as archive, open(errors, 'wb') as stderr:
                process = subprocess.Popen([program, f'--defaults-extra-file={access}', '--single-transaction', '--quick', '--no-tablespaces',
                                            '--default-character-set=utf8mb4', db['NAME']], stdout=subprocess.PIPE, stderr=stderr)
                while block := process.stdout.read(1 << 20):
                    archive.write(block)
                    tail = (tail + block)[-200:]
            if process.wait() or b'Dump completed' not in tail:
                raise CommandError(f'The dump failed: {errors.read_text(errors="replace").strip()[:500]}')

    @staticmethod
    def media(path):
        with tarfile.open(path, 'w:gz') as archive:
            archive.add(settings.MEDIA_ROOT, arcname='media')
