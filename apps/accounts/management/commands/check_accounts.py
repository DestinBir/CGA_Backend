from getpass import getpass

from django.core.management.base import BaseCommand, CommandError

from apps.accounts.models import User


class Command(BaseCommand):
    help = "Find accounts that open with a known password (asked, never written on the command line)."

    def add_arguments(self, parser):
        parser.add_argument('--lock', action='store_true',
                            help='Remove that password. The person then uses the forgotten password link.')

    def handle(self, *args, lock=False, **options):
        password = getpass('Password to look for: ')
        if not password:
            raise CommandError('Nothing to look for.')
        found = [user for user in User.objects.filter(is_active=True) if user.check_password(password)]
        for user in found:
            if lock:
                user.set_unusable_password()       # also ends every open session of the account
                user.save(update_fields=['password'])
            self.stdout.write(f'{user.get_username()} ({user.role}): {"locked" if lock else "opens with this password"}')
        self.stdout.write(f'{len(found)} account(s).')
