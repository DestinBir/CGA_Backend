from collections import Counter
from datetime import timedelta
from decimal import Decimal

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from apps.accounts.models import User
from apps.clients.models import Client
from apps.core.status import InvoiceStatus, ProjectStatus
from apps.erp.demo_records import LinkedRecords, remember, remove, silence, snapshot
from apps.erp.models import DemoRecord
from apps.finance.models import Expense, Invoice, InvoiceLineItem, Payment, Proforma, ProformaLineItem
from apps.internships.models import Department, Intern, Internship, InternshipCategory, Task
from apps.projects.models import Project
from apps.services.models import Service, ServiceFeature
from apps.website.models import Contact, Feedback, JobApplication, JobListing, PortfolioProject, Quote
from main.demo import MARKER, ErpDemo


class Command(BaseCommand):
    help = 'Ajouter des données fictives à tous les modules, ou les retirer, sans toucher aux données existantes.'

    def add_arguments(self, parser):
        parser.add_argument('--remove', action='store_true', help='Retirer les données fictives ajoutées par cette commande.')
        parser.add_argument('--with-linked', action='store_true',
                            help='Avec --remove : retirer aussi ce qui a été créé depuis à partir de ces données.')

    def handle(self, *args, **options):
        if not settings.DEBUG:
            raise CommandError('Cette commande est réservée aux environnements de développement (DEBUG=True).')

        if options['remove']:
            return self.take_away(options['with_linked'])

        self.created = Counter()
        self.today = timezone.localdate()
        with silence(), transaction.atomic():
            before = snapshot()
            self.seed()
            if not User.objects.filter(username='demo.direction').exists():
                self.created += ErpDemo().run()
            remember(before)

        total = sum(self.created.values())
        self.stdout.write(self.style.SUCCESS(f'{total} enregistrements de démonstration ajoutés.'))
        for label, count in sorted(self.created.items()):
            self.stdout.write(f'  {label}: {count}')
        self.stdout.write('Pour tout retirer : python manage.py seed_demo_data --remove')

    def take_away(self, with_linked):
        if not DemoRecord.objects.exists():
            self.stdout.write('Aucune donnée de démonstration à retirer.')
            return
        try:
            count, _ = remove(with_linked)
        except LinkedRecords as error:
            raise CommandError(
                f'Des enregistrements créés depuis dépendent des données fictives : {error}. '
                'Rien n’a été supprimé. Ajoutez --with-linked pour les retirer aussi.') from error
        self.stdout.write(self.style.SUCCESS(f'{count} lignes de démonstration retirées.'))

    def row(self, model, lookup, defaults, marker_field, *, quiet=False):
        try:
            existing = model.objects.get(**lookup)
        except model.DoesNotExist:
            existing = None
        if existing is not None:
            if not str(getattr(existing, marker_field)).startswith(MARKER):
                raise CommandError(f'Identifiant de démonstration déjà utilisé par {model._meta.label}: {lookup}')
            return existing, False

        if quiet:
            # These models send notifications or create subscriptions in save/signals.
            obj = model(**lookup, **defaults)
            model.objects.bulk_create([obj])
        else:
            obj = model.objects.create(**lookup, **defaults)
        self.created[model._meta.verbose_name_plural] += 1
        return obj, True

    def seed(self):
        topics = [
            ('Applications web', 'development', 'web', 'Python, Django, React'),
            ('Applications mobiles', 'development', 'mobile', 'Flutter, API, UX'),
            ('Gestion commerciale', 'erp_crm', 'erp', 'ERP, CRM, reporting'),
            ('Analyse de données', 'ai', 'ai', 'Python, SQL, visualisation'),
            ('Identité visuelle', 'design', 'design', 'Figma, identité, prototypage'),
            ('Infrastructure cloud', 'infrastructure', 'infra', 'Linux, Docker, cloud'),
            ('Formation numérique', 'training', 'other', 'Formation, accompagnement'),
            ('Sécurité réseau', 'infrastructure', 'infra', 'Réseau, sécurité, supervision'),
        ]
        services = []
        for i, (topic, category, _, skills) in enumerate(topics, 1):
            service, created = self.row(
                Service, {'slug': f'demo-service-{i:02d}'},
                {'name': f'{MARKER} {topic}', 'category': category,
                 'description': f'{MARKER} Présentation fictive : accompagnement en {topic.lower()}, du cadrage à la livraison.',
                 'base_price': Decimal(400 + i * 150), 'order': 100 + i},
                'name',
            )
            services.append(service)
            if created:
                for order, feature in enumerate(skills.split(', ')):
                    ServiceFeature.objects.create(service=service, feature=feature, order=order)
                    self.created[ServiceFeature._meta.verbose_name_plural] += 1

        department, _ = self.row(
            Department, {'slug': 'demo-departement'},
            {'name': f'{MARKER} Département numérique', 'description': f'{MARKER} Département fictif.'},
            'name',
        )
        category, _ = self.row(
            InternshipCategory, {'slug': 'demo-stage'},
            {'name': f'{MARKER} Stage numérique', 'description': f'{MARKER} Catégorie fictive.'},
            'name',
        )

        internships = []
        for i in range(1, 13):
            topic, _, _, skills = topics[(i - 1) % len(topics)]
            internship, _ = self.row(
                Internship, {'slug': f'demo-stage-{i:02d}'},
                {'title': f'{MARKER} Stage {topic} {i:02d}', 'category': category, 'department': department,
                 'duration': '3 mois', 'location': 'Bukavu', 'work_mode': ('hybrid', 'remote', 'onsite')[i % 3],
                 'available_positions': 1 + i % 3, 'status': 'published',
                 'deadline': self.today + timedelta(days=30 + i * 3),
                 'description': f'{MARKER} Offre fictive pour découvrir {topic.lower()} au sein d’une équipe.',
                 'responsibilities': 'Participer aux ateliers, réaliser des prototypes et documenter les livraisons.',
                 'requirements': f'Notions de {skills}.', 'benefits': 'Mentorat et apprentissage pratique.',
                 'required_skills': skills, 'tags': 'démonstration, apprentissage'},
                'title',
            )
            internships.append(internship)

            intern, intern_created = self.row(
                Intern, {'slug': f'demo-stagiaire-{i:02d}'},
                {'full_name': f'{MARKER} Stagiaire {i:02d}', 'internship': internship,
                 'university': 'Université fictive', 'country': 'RDC',
                 'bio': f'{MARKER} Profil fictif intéressé par {topic.lower()}.',
                 'skills': skills, 'projects': 'Prototype de démonstration et documentation.',
                 'achievements': 'Participation aux ateliers et présentations.',
                 'start_date': self.today - timedelta(days=10 + i),
                 'end_date': self.today + timedelta(days=60 + i),
                 'completion_percentage': 10 + i * 5, 'status': 'active', 'is_public': True},
                'full_name',
            )
            if intern_created:
                for task_index, title in enumerate(('Préparer le projet', 'Réaliser un prototype'), 1):
                    Task.objects.create(
                        intern=intern, title=f'{MARKER} {title}',
                        description='Tâche fictive de démonstration.',
                        status='done' if task_index == 1 else 'in_progress',
                        completed_at=timezone.now() if task_index == 1 else None,
                        due_date=self.today + timedelta(days=task_index * 7),
                    )
                    self.created[Task._meta.verbose_name_plural] += 1

        for i in range(1, 17):
            topic, _, portfolio_category, skills = topics[(i - 1) % len(topics)]
            service = services[(i - 1) % len(services)]
            client, _ = self.row(
                Client, {'customer_code': f'DEMO-C-{i:03d}'},
                {'name': f'{MARKER} Organisation fictive {i:02d}', 'email': f'demo-client-{i:02d}@example.invalid',
                 'phone': '', 'contact_person': f'{MARKER} Contact {i:02d}', 'client_type': 'company',
                 'status': ('active', 'prospect', 'inactive')[i % 3],
                 'notes': f'{MARKER} Données fictives, ne pas contacter.'},
                'name', quiet=True,
            )
            project, _ = self.row(
                Project, {'project_code': f'DEMO-P-{i:03d}'},
                {'name': f'{MARKER} Projet {topic} {i:02d}', 'client': client, 'service': service,
                 'description': f'{MARKER} Projet fictif de {topic.lower()}.',
                 'budget': Decimal(1000 + i * 300), 'progress_percent': (i * 13) % 100,
                 'status': (ProjectStatus.ACTIVE, ProjectStatus.REVIEW, ProjectStatus.DRAFT)[i % 3],
                 'start_date': self.today - timedelta(days=15 + i * 2),
                 'deadline': self.today + timedelta(days=45 + i * 3),
                 'notes': f'{MARKER} Données fictives.'},
                'name', quiet=True,
            )
            amount = Decimal(500 + i * 100)
            invoice, invoice_created = self.row(
                Invoice, {'invoice_number': f'DEMO-FACT-{i:03d}'},
                {'client': client, 'project': project, 'amount': amount, 'tax_rate': Decimal('0'),
                 'issue_date': self.today - timedelta(days=15 + i),
                 'due_date': self.today + timedelta(days=15 + i),
                 'status': InvoiceStatus.SENT if i % 3 else InvoiceStatus.DRAFT,
                 'sent_date': timezone.now() if i % 3 else None,
                 'notes': f'{MARKER} Facture fictive, sans valeur comptable.'},
                'notes', quiet=True,
            )
            if invoice_created:
                InvoiceLineItem.objects.create(invoice=invoice, libelle=f'{MARKER} {topic}', quantity=1, unit_price=amount)
                self.created[InvoiceLineItem._meta.verbose_name_plural] += 1
                if i % 3:
                    Payment.objects.create(
                        client=client, invoice=invoice, amount=amount if i % 2 else amount / 2,
                        payment_method='bank_transfer', payment_date=self.today,
                        reference=f'DEMO-PAY-{i:03d}', notes=f'{MARKER} Paiement fictif.',
                    )
                    self.created[Payment._meta.verbose_name_plural] += 1

            if i <= 12:
                proforma, proforma_created = self.row(
                    Proforma, {'proforma_number': f'DEMO-PRO-{i:03d}'},
                    {'client': client, 'project': project, 'amount': amount, 'tax_rate': Decimal('0'),
                     'issue_date': self.today, 'expiry_date': self.today + timedelta(days=30),
                     'status': InvoiceStatus.DRAFT, 'description': f'{MARKER} Proposition fictive.',
                     'notes': f'{MARKER} Proforma fictif, sans valeur comptable.'},
                    'notes',
                )
                if proforma_created:
                    ProformaLineItem.objects.create(proforma=proforma, libelle=f'{MARKER} {topic}', quantity=1, unit_price=amount)
                    self.created[ProformaLineItem._meta.verbose_name_plural] += 1

                self.row(
                    Expense, {'description': f'{MARKER} Dépense fictive {i:02d}'},
                    {'category': ('software', 'equipment', 'transport')[i % 3],
                     'amount': Decimal(50 + i * 25), 'expense_date': self.today - timedelta(days=i),
                     'project': project, 'notes': f'{MARKER} Dépense fictive.'},
                    'description',
                )
                self.row(
                    PortfolioProject, {'slug': f'demo-projet-{i:02d}'},
                    {'title': f'{MARKER} Réalisation {topic} {i:02d}', 'category': portfolio_category,
                     'description': f'{MARKER} Réalisation fictive illustrant un projet de {topic.lower()}.',
                     'year': self.today.year, 'client_name': client.name, 'project': project, 'service': service},
                    'title',
                )
                self.row(
                    Quote, {'email': f'demo-devis-{i:02d}@example.invalid'},
                    {'company_name': client.name, 'contact_name': f'{MARKER} Contact {i:02d}', 'phone': '',
                     'service': service, 'project_title': f'{MARKER} Devis {topic} {i:02d}',
                     'project_description': f'{MARKER} Demande fictive.', 'status': ('pending', 'reviewing')[i % 2],
                     'notes': f'{MARKER} Données fictives.'},
                    'project_title', quiet=True,
                )
                self.row(
                    Contact, {'email': f'demo-contact-{i:02d}@example.invalid'},
                    {'name': f'{MARKER} Contact {i:02d}', 'subject': f'{MARKER} Demande {topic}',
                     'message': f'{MARKER} Message fictif de démonstration.',
                     'status': ('new', 'in_progress', 'resolved')[i % 3]},
                    'name', quiet=True,
                )
                self.row(
                    Feedback, {'email': f'demo-avis-{i:02d}@example.invalid'},
                    {'name': f'{MARKER} Client fictif {i:02d}', 'subject': f'{MARKER} Retour sur {topic}',
                     'message': f'{MARKER} Avis fictif illustrant une collaboration autour de {topic.lower()}.',
                     'rating': 3 + i % 3, 'status': 'approved', 'service': service},
                    'subject',
                )

            if i <= 10:
                self.row(
                    JobListing, {'slug': f'demo-emploi-{i:02d}'},
                    {'title': f'{MARKER} Poste {topic} {i:02d}', 'description': f'{MARKER} Offre d’emploi fictive.',
                     'job_type': ('cdi', 'cdd', 'freelance')[i % 3], 'required_skills': skills,
                     'location': 'Bukavu', 'contact_email': 'demo-emploi@example.invalid',
                     'status': 'published', 'deadline': self.today + timedelta(days=30 + i)},
                    'title',
                )

            self.row(
                JobApplication, {'email': f'demo-candidature-{i:02d}@example.invalid'},
                {'full_name': f'{MARKER} Candidat fictif {i:02d}', 'application_type': 'internship',
                 'internship': internships[(i - 1) % len(internships)],
                 'desired_position': f'{MARKER} Stage {topic}', 'cover_letter': f'{MARKER} Motivation fictive.',
                 'skills': skills, 'status': ('new', 'screening', 'interview')[i % 3], 'consent': True},
                'full_name', quiet=True,
            )
