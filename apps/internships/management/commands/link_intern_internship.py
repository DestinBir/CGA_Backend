"""Script de configuration unique : lie le stage au stagiaire, active le user
et fixe date_joined pour les autres utilisateurs.

Usage (version déployée) :
    python manage.py link_intern_internship
    python manage.py link_intern_internship --dry-run   # prévisualiser sans modifier
"""

from datetime import date, datetime

from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone

from apps.accounts.models import User
from apps.internships.models import Intern, Internship


class Command(BaseCommand):
    help = 'Lie le stage au stagiaire, active le user et fixe date_joined des autres users.'

    def add_arguments(self, parser):
        parser.add_argument('--username', default='Gilles', help='Nom d\'utilisateur du stagiaire')
        parser.add_argument('--full-name', default='Gilles Batano Kulama', help='Nom complet du stagiaire (si création)')
        parser.add_argument('--internship', default='Data Scientist Beginner', help='Titre du stage')
        parser.add_argument('--start-date', default='2026-06-24', help='Date de début (YYYY-MM-DD)')
        parser.add_argument('--end-date', default='2026-07-26', help='Date de fin (YYYY-MM-DD)')
        parser.add_argument('--date-joined', default='2023-07-20', help='Date d\'inscription à appliquer aux autres users (YYYY-MM-DD)')
        parser.add_argument('--dry-run', action='store_true', help='Affiche ce qui serait fait sans rien modifier')

    def handle(self, *args, **options):
        username = options['username']
        internship_title = options['internship']
        start = date.fromisoformat(options['start_date'])
        end = date.fromisoformat(options['end_date'])
        dry_run = options['dry_run']

        date_joined = timezone.make_aware(datetime.fromisoformat(options['date_joined']))
        if timezone.is_naive(date_joined):
            date_joined = timezone.make_aware(date_joined)

        self.stdout.write(self.style.HTTP_INFO('=== 1/3 Lien du stage au stagiaire ==='))

        user = User.objects.filter(username__iexact=username).first()
        if not user:
            raise CommandError(f'Aucun utilisateur trouvé pour "{username}".')
        self.stdout.write(f'User : {user.username} (pk={user.pk}, email={user.email}, role={user.role})')

        if not user.is_active:
            self.stdout.write(f'  - is_active: 0 -> 1')
            if not dry_run:
                user.is_active = True
                user.save(update_fields=['is_active'])
        else:
            self.stdout.write('  - is_active déjà 1')

        internships = list(Internship.objects.filter(title__iexact=internship_title))
        if not internships:
            internships = list(Internship.objects.filter(title__icontains=internship_title))
        if not internships:
            raise CommandError(f'Aucun stage trouvé pour "{internship_title}".')
        if len(internships) > 1:
            raise CommandError(f'Plusieurs stages correspondent à "{internship_title}": {[i.pk for i in internships]}')
        internship = internships[0]

        interns = list(Intern.objects.filter(user=user))
        if not interns:
            interns = list(Intern.objects.filter(full_name__icontains=user.get_full_name() or user.username))
        if not interns:
            self.stdout.write(f'  - aucun stagiaire existant, création pour {user.username}')
            if dry_run:
                self.stdout.write(self.style.WARNING('Dry-run : le stagiaire n\'a pas été créé.'))
                return
            intern = Intern.objects.create(
                user=user,
                full_name=options['full_name'],
                internship=internship,
                start_date=start,
                end_date=end,
                status='active',
                is_public=True,
                created_by=user,
                updated_by=user,
            )
            self.stdout.write(f'Stagiaire créé : {intern.full_name} (pk={intern.pk})')
        elif len(interns) > 1:
            raise CommandError(f'Plusieurs stagiaires pour "{username}": {[i.pk for i in interns]}')
        else:
            intern = interns[0]

        self.stdout.write(f'Stagiaire : {intern.full_name} (pk={intern.pk})')
        self.stdout.write(f'Stage     : {internship.title} (pk={internship.pk}, status={internship.status})')

        if intern.internship_id != internship.pk:
            self.stdout.write(f'  - internship: {intern.internship or "-"} -> {internship.title}')
        if intern.start_date != start:
            self.stdout.write(f'  - start_date: {intern.start_date} -> {start}')
        if intern.end_date != end:
            self.stdout.write(f'  - end_date: {intern.end_date} -> {end}')

        if not dry_run:
            intern.internship = internship
            intern.start_date = start
            intern.end_date = end
            intern.save()

        self.stdout.write(self.style.HTTP_INFO('=== 2/3 date_joined des autres users ==='))
        others = User.objects.exclude(pk=user.pk).filter(is_superuser=False)
        other_count = others.exclude(date_joined=date_joined).count()
        self.stdout.write(f'{other_count} user(s) (hors {user.username}) auront date_joined={date_joined:%Y-%m-%d}')
        if not dry_run and other_count:
            others.exclude(date_joined=date_joined).update(date_joined=date_joined)

        self.stdout.write(self.style.HTTP_INFO('=== 3/3 Résumé ==='))
        self.stdout.write(f'User {user.username}: is_active={user.is_active}, role={user.role}')
        self.stdout.write(f'Stagiaire {intern.full_name}: stage={intern.internship}, {intern.start_date} -> {intern.end_date}')

        if dry_run:
            self.stdout.write(self.style.WARNING('Dry-run : aucune modification effectuée.'))
        else:
            self.stdout.write(self.style.SUCCESS('Terminé.'))
