"""
Management command to reset and repopulate mock data.
Keeps: partners, technologies, site settings, core team.
Clears and recreates: clients, projects, finance, internships, services.
"""

from datetime import date, timedelta
from decimal import Decimal
from random import choice, randint, uniform
from django.core.management.base import BaseCommand
from django.utils import timezone
from django.contrib.auth import get_user_model

User = get_user_model()


CLEAR_ORDER = [
    'finance',       # Payment, Expense, ProformaLineItem, Proforma, InvoiceLineItem, Invoice
    'projects',      # Project
    'clients',       # Client
    'internships',   # Intern, Task, Evaluation, WeeklyReport, Remark, Certificate, etc.
    'website',       # JobApplication, JobListing (except kept models)
]

KEEP_MODELS = [
    'Technology',
    'Partner',
    'SiteSettings',
    'TeamMember',
]

EXPENSE_CATEGORIES = ['salary', 'equipment', 'software', 'rent', 'utilities', 'marketing', 'transport', 'other']
PAYMENT_METHODS = ['cash', 'bank_transfer', 'mobile_money', 'check', 'card']


class Command(BaseCommand):
    help = 'Reset database and create fresh mock data'

    def handle(self, *args, **options):
        self.stdout.write('Clearing existing data (keeping partners, technologies, site settings, core team)...')
        self._clear_data()
        self.stdout.write(self.style.SUCCESS('Data cleared.'))

        self.stdout.write('Creating mock data...')
        self._create_clients()
        self._create_projects()
        self._create_invoices()
        self._create_proformas()
        self._create_payments()
        self._create_expenses()
        self._create_internships()
        self._create_mentors()
        self._create_interns()
        self._create_intern_tasks()
        self._create_weekly_reports()
        self._create_evaluations()
        self.stdout.write(self.style.SUCCESS('Mock data created.'))

    def _clear_data(self):
        from django.apps import apps
        # Clear in reverse dependency order
        for app_label in CLEAR_ORDER:
            app_config = apps.get_app_config(app_label)
            for model in reversed(list(app_config.get_models())):
                if model.__name__ not in KEEP_MODELS:
                    model.objects.all().delete()
                    self.stdout.write(f'  Cleared {model.__name__}')

    # ─── CLIENTS ──────────────────────────────────────────────

    def _create_clients(self):
        from apps.clients.models import Client
        data = [
            ('Ministère des Finances RDC', 'Kinshasa', 'info@finances.gouv.cd', '+243812345678', 'government'),
            ('Banque Centrale du Congo', 'Kinshasa', 'contact@bcc.cd', '+243819876543', 'government'),
            ('Université de Bukavu', 'Bukavu', 'info@univbukavu.ac.cd', '+243977654321', 'government'),
            ('Hôtel Résidence Kivu', 'Bukavu', 'contact@hotelkivu.com', '+243990112233', 'company'),
            ('Clinique Espoir', 'Bukavu', 'info@cliniquespoir.cd', '+243978765432', 'company'),
            ('Agence pour la Promotion des Investissements', 'Kinshasa', 'info@apci.gouv.cd', '+243815566778', 'government'),
            ('TechStar SARL', 'Bukavu', 'contact@techstar.cd', '+243993344556', 'company'),
            ('Groupe Sucrier Congolais', 'Lubumbashi', 'info@groupsucrier.cd', '+243977889900', 'company'),
            ('Radio Télévision Nationale Congolaise', 'Kinshasa', 'info@rtnc.cd', '+243812223344', 'government'),
            ('Kabika Logistics', 'Goma', 'contact@kabikalogistics.cd', '+243990055667', 'company'),
        ]
        for name, city, email, phone, ctype in data:
            Client.objects.create(
                name=name,
                city=city,
                email=email,
                phone=phone,
                client_type=ctype,
                contact_person=name,
            )
        self.stdout.write(f'  Created {len(data)} clients')

    # ─── PROJECTS ─────────────────────────────────────────────

    def _create_projects(self):
        from apps.clients.models import Client
        from apps.projects.models import Project
        from apps.accounts.models import User

        clients = list(Client.objects.all())
        managers = list(User.objects.filter(role__in=['admin', 'project_manager']))
        data = [
            ('Plateforme E-Government', 'Portail de services publics en ligne', 'active', 95),
            ('Core Banking System v2', 'Mise à jour du système bancaire central', 'active', 60),
            ('Site Institutionnel UCB', 'Refonte du portail universitaire', 'active', 80),
            ('Application Mobile Hôtelière', 'App de réservation et gestion hôtelière', 'active', 45),
            ('Dossier Médical Électronique', 'Système de gestion des patients', 'active', 30),
            ('Plateforme API Gouvernementale', 'API Gateway pour services publics', 'active', 70),
            ('ERP Gestion Commerciale', 'Solution ERP pour PME', 'active', 55),
            ('Site Vitrine Groupe Sucrier', 'Site corporate avec catalogue', 'completed', 100),
            ('Application Streaming RTNC', 'Plateforme de streaming pour la télé nationale', 'active', 25),
            ('Système de Tracking Logistique', 'Solution de suivi des expéditions', 'active', 15),
        ]
        for title, desc, status, progress in data:
            Project.objects.create(
                name=title,
                description=desc,
                status=status,
                progress_percent=progress,
                start_date=date.today() - timedelta(days=randint(30, 365)),
                deadline=date.today() + timedelta(days=randint(30, 180)) if status == 'active' else date.today(),
                client=choice(clients),
                project_manager=choice(managers) if managers else None,
                budget=Decimal(str(randint(5000, 50000))),
            )
        self.stdout.write(f'  Created {len(data)} projects')

    # ─── INVOICES ─────────────────────────────────────────────

    def _create_invoices(self):
        from datetime import datetime
        from apps.finance.models import Invoice
        from apps.clients.models import Client
        from apps.core.status import InvoiceStatus

        clients = list(Client.objects.all())
        statuses = [InvoiceStatus.DRAFT, InvoiceStatus.SENT, InvoiceStatus.PAID, InvoiceStatus.CANCELLED]

        for i in range(30):
            client = choice(clients)
            status = choice(statuses)
            amount = Decimal(str(round(uniform(500, 25000), 2)))
            issue = date.today() - timedelta(days=randint(1, 180))
            due = issue + timedelta(days=30)
            sent = None
            if status in [InvoiceStatus.SENT, InvoiceStatus.PAID]:
                sent = timezone.make_aware(
                    datetime.combine(issue + timedelta(days=randint(1, 5)), datetime.min.time())
                )

            Invoice.objects.create(
                client=client,
                amount=amount,
                status=status,
                issue_date=issue,
                due_date=due,
                sent_date=sent,
                tax_rate=Decimal('16.00'),
                notes=f'Facture test pour {client.name}',
            )
        self.stdout.write('  Created 30 invoices')

    # ─── PROFORMAS ────────────────────────────────────────────

    def _create_proformas(self):
        from datetime import datetime
        from apps.finance.models import Proforma
        from apps.clients.models import Client
        from apps.core.status import InvoiceStatus

        clients = list(Client.objects.all())
        statuses = [InvoiceStatus.DRAFT, InvoiceStatus.SENT, InvoiceStatus.CANCELLED]

        for i in range(15):
            client = choice(clients)
            status = choice(statuses)
            amount = Decimal(str(round(uniform(300, 15000), 2)))
            issue = date.today() - timedelta(days=randint(1, 90))
            sent = None
            if status == InvoiceStatus.SENT:
                sent = timezone.make_aware(
                    datetime.combine(issue + timedelta(days=randint(1, 3)), datetime.min.time())
                )

            Proforma.objects.create(
                client=client,
                amount=amount,
                status=status,
                issue_date=issue,
                expiry_date=issue + timedelta(days=30),
                sent_date=sent,
                tax_rate=Decimal('16.00'),
            )
        self.stdout.write('  Created 15 proformas')

    # ─── PAYMENTS ─────────────────────────────────────────────

    def _create_payments(self):
        from apps.finance.models import Invoice, Payment
        from apps.clients.models import Client
        from apps.core.status import InvoiceStatus

        paid_invoices = list(Invoice.objects.filter(status=InvoiceStatus.PAID))
        clients = list(Client.objects.all())

        for invoice in paid_invoices:
            method = choice(PAYMENT_METHODS)
            Payment.objects.create(
                client=invoice.client,
                invoice=invoice,
                amount=invoice.amount,
                payment_method=method,
                payment_date=invoice.due_date - timedelta(days=randint(0, 10)),
                reference=f'PAY-{invoice.invoice_number}',
            )
        # Add some payments without invoices
        for _ in range(5):
            Payment.objects.create(
                client=choice(clients),
                amount=Decimal(str(round(uniform(100, 5000), 2))),
                payment_method=choice(PAYMENT_METHODS),
                payment_date=date.today() - timedelta(days=randint(1, 60)),
            )
        self.stdout.write(f'  Created payments for {len(paid_invoices)} paid invoices + 5 extras')

    # ─── EXPENSES ─────────────────────────────────────────────

    def _create_expenses(self):
        from apps.finance.models import Expense

        for _ in range(25):
            cat = choice(EXPENSE_CATEGORIES)
            Expense.objects.create(
                category=cat,
                description=f'Dépense {cat} - {randint(1, 999)}',
                amount=Decimal(str(round(uniform(50, 8000), 2))),
                expense_date=date.today() - timedelta(days=randint(1, 90)),
            )
        self.stdout.write('  Created 25 expenses')

    # ─── INTERNSHIPS ──────────────────────────────────────────

    def _create_internships(self):
        from apps.internships.models import Internship, Department, InternshipCategory, Internship

        dept = Department.objects.first()
        if not dept:
            dept = Department.objects.create(name='Développement', slug='developpement', is_active=True)

        cat = InternshipCategory.objects.first()
        if not cat:
            cat = InternshipCategory.objects.create(name='Développement Web', slug='developpement-web')

        internships_data = [
            ('Développeur Django Junior', 'Stage développeur Django/DRF', 'Développer des APIs REST avec Django REST Framework', 'Connaissances en Python et Django', 'Tutorat, expérience pratique'),
            ('Assistant DevOps', 'Stage infrastructure et CI/CD', 'Gérer les déploiements et l\'infrastructure cloud', 'Notions en Linux, Docker, CI/CD', 'Certification, expérience cloud'),
            ('Stagiaire Frontend React', 'Stage développeur frontend React/Next.js', 'Développer des interfaces utilisateur modernes', 'Connaissances en JavaScript/React', 'Portfolio, mentorat'),
            ('Analyste Data Junior', 'Stage analyse de données et BI', 'Analyser des données et créer des rapports BI', 'Notions en SQL, Python, statistiques', 'Formation continue, projet réel'),
            ('Assistant UI/UX Design', 'Stage design d\'interfaces', 'Créer des maquettes et prototypes UI/UX', 'Connaissances en Figma, design thinking', 'Portfolio, certification'),
        ]
        for title, desc, responsibilities, requirements, benefits in internships_data:
            Internship.objects.create(
                title=title,
                description=desc,
                responsibilities=responsibilities,
                requirements=requirements,
                benefits=benefits,
                deadline=date.today() + timedelta(days=randint(30, 90)),
                department=dept,
                category=cat,
                location='Bukavu',
                duration='3 mois',
                status='published',
            )
        self.stdout.write(f'  Created {len(internships_data)} internships')

    # ─── MENTORS ──────────────────────────────────────────────

    def _create_mentors(self):
        from apps.accounts.models import User
        from apps.internships.models import Mentor

        staff = User.objects.filter(role__in=['admin', 'direction', 'project_manager'], is_active=True)
        data = [
            ('Développement', 'Lead Développeur', 'Django, DRF, PostgreSQL, Docker, CI/CD'),
            ('Développement', 'Architecte DevOps', 'Linux, Kubernetes, Terraform, AWS'),
            ('Développement', 'Tech Lead Frontend', 'React, Next.js, TypeScript, Tailwind'),
            ('Finance', 'Analyste Senior', 'SQL, Python, Power BI, Statistiques'),
            ('Développement', 'Design Lead', 'Figma, Design System, Prototypage'),
        ]
        mentors_created = 0
        for (dept_name, title, expertise), user in zip(data, staff):
            if Mentor.objects.filter(user=user).exists():
                continue
            Mentor.objects.create(
                user=user,
                title=title,
                expertise=expertise,
                bio=f'{user.get_full_name()} encadre les stagiaires chez CGA.',
                is_active=True,
            )
            mentors_created += 1
        self.stdout.write(f'  Created {mentors_created} mentors')

    # ─── INTERNS ──────────────────────────────────────────────

    def _create_interns(self):
        from apps.internships.models import Intern, Internship, Mentor

        internships = list(Internship.objects.filter(status='published'))
        mentors = list(Mentor.objects.all())
        interns_data = [
            ('Patrick MUGISHA', 'UCB Bukavu', 'RDC', 'Python, Django, REST APIs'),
            ('Grace NYIRAMANA', 'Univ. du Rwanda', 'Rwanda', 'Docker, Kubernetes, CI/CD'),
            ('Yves KALUME', 'UCB Bukavu', 'RDC', 'React, Next.js, TypeScript'),
            ('Chantal MUKOBWA', 'Univ. de Kinshasa', 'RDC', 'SQL, Pandas, BI'),
            ('Dieu-Merci BAZIZANE', 'UCA Goma', 'RDC', 'Figma, UI/UX, Prototypage'),
            ('Aline KAVIRA', 'UCB Bukavu', 'RDC', 'Django, PostgreSQL, Docker'),
            ('Jean-Claude BAHATI', 'Univ. de Lubumbashi', 'RDC', 'React Native, Node.js'),
        ]
        count = 0
        for i, (full_name, university, country, skills) in enumerate(interns_data):
            internship = internships[i % len(internships)]
            mentor = mentors[i % len(mentors)] if mentors else None
            start = date.today() - timedelta(days=randint(30, 90))
            status = choice(['active', 'active', 'completed', 'withdrawn'])
            if status == 'completed':
                end = start + timedelta(days=randint(60, 120))
            else:
                end = date.today() + timedelta(days=randint(20, 60))

            Intern.objects.create(
                internship=internship,
                mentor=mentor,
                full_name=full_name,
                university=university,
                country=country,
                bio=f'{full_name} est stagiaire chez CGA en {internship.title}.',
                skills=skills,
                projects='REST API, tableau de bord, site vitrine',
                achievements='Livraison de 3 sprints, démo client réussie',
                github='https://github.com/',
                linkedin='https://linkedin.com/',
                portfolio='https://example.com/',
                start_date=start,
                end_date=end,
                completion_percentage=randint(10, 100),
                status=status,
                is_public=True,
            )
            count += 1
        self.stdout.write(f'  Created {count} interns')

    # ─── INTERN TASKS ─────────────────────────────────────────

    def _create_intern_tasks(self):
        from apps.internships.models import Intern, Task

        interns = list(Intern.objects.all())
        task_pool = [
            ('Mettre en place l\'environnement de développement', 'Installer les outils, configurer le repo et les dépendances.'),
            ('Créer le modèle de données', 'Concevoir et implémenter les modèles Django avec migrations.'),
            ('Développer une API REST', 'Créer les endpoints CRUD avec DRF et la documentation.'),
            ('Implémenter les tests unitaires', 'Couvrir les vues et services principaux avec des tests.'),
            ('Corriger les bugs de la session précédente', 'Analyser et résoudre les tickets ouverts.'),
            ('Intégrer le frontend au backend', 'Connecter les composants UI aux endpoints API.'),
            ('Optimiser les requêtes', 'Réduire le nombre de requêtes N+1 et ajouter des index.'),
            ('Documenter l\'architecture', 'Rédiger la documentation technique du module.'),
        ]
        statuses = ['todo', 'in_progress', 'review', 'done', 'blocked']
        count = 0
        for intern in interns:
            for title, description in task_pool[:randint(3, 5)]:
                status = choice(statuses)
                Task.objects.create(
                    intern=intern,
                    title=title,
                    description=description,
                    status=status,
                    due_date=date.today() + timedelta(days=randint(-5, 20)),
                    completed_at=timezone.now() if status == 'done' else None,
                    mentor_feedback='Bon travail, à approfondir sur les points X et Y.' if status == 'done' else '',
                )
                count += 1
        self.stdout.write(f'  Created {count} intern tasks')

    # ─── WEEKLY REPORTS ───────────────────────────────────────

    def _create_weekly_reports(self):
        from apps.internships.models import Intern, WeeklyReport

        interns = list(Intern.objects.filter(status__in=['active', 'completed']))
        count = 0
        for intern in interns:
            for offset in range(randint(2, 4)):
                week_end = date.today() - timedelta(days=offset * 7 + randint(0, 3))
                week_start = week_end - timedelta(days=6)
                WeeklyReport.objects.create(
                    intern=intern,
                    week_start=week_start,
                    week_end=week_end,
                    summary=f'Cette semaine j\'ai avancé sur les tâches de {intern.internship.title}.',
                    completed_tasks='API développées, bugs corrigés, revue de code.',
                    blockers='En attente des accès à la base de production.',
                    next_steps='Finaliser le module et préparer la démo.',
                    attendance_days=Decimal('5.0'),
                    mentor_feedback='Bon rythme, continuer ainsi.',
                    submitted_at=timezone.now() - timedelta(days=offset * 7),
                )
                count += 1
        self.stdout.write(f'  Created {count} weekly reports')

    # ─── EVALUATIONS ──────────────────────────────────────────

    def _create_evaluations(self):
        from apps.internships.models import Evaluation, Intern, Mentor

        interns = list(Intern.objects.all())
        count = 0
        for intern in interns:
            if intern.status != 'completed':
                continue
            Evaluation.objects.create(
                intern=intern,
                mentor=intern.mentor,
                title='Évaluation finale',
                technical_score=randint(60, 98),
                communication_score=randint(55, 95),
                autonomy_score=randint(60, 100),
                feedback=f'{intern.full_name} a montré une belle progression durant son stage.',
                recommendation='Peut-être recruté(e) pour un poste junior.',
                is_final=True,
            )
            count += 1
        self.stdout.write(f'  Created {count} evaluations')
