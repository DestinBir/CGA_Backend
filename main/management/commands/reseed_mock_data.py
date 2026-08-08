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
        from clients.models import Client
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
        from clients.models import Client
        from projects.models import Project
        from accounts.models import User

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
        from finance.models import Invoice
        from clients.models import Client
        from core.status import InvoiceStatus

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
        from finance.models import Proforma
        from clients.models import Client
        from core.status import InvoiceStatus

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
        from finance.models import Invoice, Payment
        from clients.models import Client
        from core.status import InvoiceStatus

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
        from finance.models import Expense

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
        from internships.models import Internship, Department, InternshipCategory, Internship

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
