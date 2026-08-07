from django.core.management.base import BaseCommand

from apps.core.models import Permission, Role
from apps.settings.models import CompanySettings


class Command(BaseCommand):
    help = 'Crée les permissions, rôles et paramètres par défaut.'

    def add_arguments(self, parser):
        parser.add_argument('--create-superuser', action='store_true', help='Crée un super utilisateur admin/admin123')

    def handle(self, *args, **options):
        Permission.ensure()
        self.stdout.write(self.style.SUCCESS('Permissions créées.'))

        role_defs = {
            'super_admin': ('Super Admin', list(Permission.objects.all())),
            'manager': ('Manager', [p for p in Permission.objects.all() if p.action in ('view', 'create', 'update', 'approve', 'export')]),
            'commercial': ('Commercial', [p for p in Permission.objects.all() if p.module in ('customers', 'quotations', 'proformas', 'orders') and p.action in ('view', 'create', 'update', 'export')]),
            'production': ('Production', [p for p in Permission.objects.all() if p.module in ('orders', 'production', 'inventory') and p.action in ('view', 'create', 'update')]),
            'comptable': ('Comptable', [p for p in Permission.objects.all() if p.module in ('invoices', 'payments', 'customers', 'reports') and p.action in ('view', 'create', 'update', 'export', 'approve')]),
            'magasinier': ('Magasinier', [p for p in Permission.objects.all() if p.module in ('inventory', 'orders') and p.action in ('view', 'create', 'update')]),
            'livreur': ('Livreur', [p for p in Permission.objects.all() if p.module in ('deliveries', 'orders') and p.action in ('view', 'update')]),
        }
        for code, (name, perms) in role_defs.items():
            role, _ = Role.objects.get_or_create(code=code, defaults={'name': name, 'is_system': True})
            role.name = name
            role.is_system = True
            role.save()
            role.permissions.set(perms)
            self.stdout.write(f'  Rôle {name} prêt ({role.permissions.count()} permissions).')

        CompanySettings.get()
        self.stdout.write(self.style.SUCCESS('Paramètres d’entreprise initialisés.'))

        if options['create_superuser']:
            from apps.authentication.models import User
            if not User.objects.filter(username='admin').exists():
                User.objects.create_superuser(username='admin', password='admin123', email='admin@jps.local')
                self.stdout.write(self.style.SUCCESS('Super utilisateur créé : admin / admin123'))
            else:
                self.stdout.write('Super utilisateur admin existe déjà.')
