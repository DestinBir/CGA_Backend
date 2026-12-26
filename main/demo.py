"""Fictitious records for every ERP module: one coherent small company over twelve months.

Records go through the real services, so statuses, histories and the ledger agree with
each other. People are invented; every address ends in ``example.invalid``.
"""

import io
from collections import Counter
from datetime import date, datetime, time, timedelta
from decimal import Decimal

from django.core.files.base import ContentFile
from django.utils import timezone

from apps.access.models import Role, UserRole
from apps.accounting import documents as ledger
from apps.accounting import services as accounting
from apps.accounting.chart import account
from apps.accounting.models import (
    Budget,
    BudgetLine,
    ExchangeRate,
    PayrollRun,
    Payslip,
    Period,
    Supplier,
    SupplierBill,
    TreasuryAccount,
)
from apps.accounts.models import User
from apps.clients.models import Client, ClientDocument
from apps.communications.models import Audience, MessageTemplate, Suppression
from apps.communications.services import set_target
from apps.crm import services as crm
from apps.crm.models import (
    ContactPerson,
    Contract,
    FollowUp,
    Interaction,
    Lead,
    Opportunity,
    Organization,
    Partnership,
    Proposal,
)
from apps.dashboard.models import ActivityLog, Conversation, Message, Notification, TeamReportHistory, Visite
from apps.documents import services as library
from apps.documents.models import Document, DocumentCategory, DocumentVersion
from apps.finance.models import Award, Expense, FinancialReport, Invoice, InvoiceLineItem, Payment, Transaction
from apps.hr import services as hr
from apps.hr.models import (
    Attendance,
    Employee,
    EmployeeDocument,
    EmploymentContract,
    LeaveRequest,
    LeaveType,
    PerformanceReview,
    SalaryRecord,
)
from apps.integrations.models import ApiClient, ApiKey, ApiRequestLog, Integration, WebhookDelivery, WebhookEndpoint
from apps.interns.models import CohortMember, InternAttendance, InternshipCohort
from apps.internships.models import Certificate, Department, Evaluation, Intern, Mentor, Remark, WeeklyReport
from apps.organization import services as organization
from apps.organization.models import Announcement, Branch, CompanyProfile, DepartmentDetail, JobPosition, Team
from apps.products import services as products
from apps.products.models import Environment, Maintenance, Product, Release
from apps.projects.models import Project, ProjectDocument, ProjectMilestone
from apps.recruitment import services as recruitment
from apps.recruitment.models import CandidateNote, Interview, InterviewEvaluation, JobCategory, JobOffer
from apps.startups.models import Cohort, Founder, FundingRound, MentoringSession, Startup, StartupKPI, StartupMilestone
from apps.subscriptions import services as subscriptions
from apps.subscriptions.models import Customer, Plan, Subscription, SubscriptionInvoice, UsageRecord
from apps.training import services as training
from apps.training.models import (
    Assessment,
    AssessmentResult,
    CertificateTemplate,
    Course,
    Enrollment,
    Instructor,
    Participant,
    Program,
    TrainingCohort,
    TrainingResource,
)
from apps.website.models import (
    JobApplication,
    JobListing,
    Newsletter,
    NewsletterLog,
    NewsletterSubscription,
    NewsletterUnsubscribe,
    Partner,
    Testimonial,
)
from apps.work import services as work
from apps.work.models import ProjectTask, TaskAttachment, TaskComment, TimeEntry

MARKER = '[Démo]'
D = Decimal
TEAM = [  # login, first name, last name, account role, added role, department, position, monthly salary
    ('direction', 'Aline', 'Bahati', 'direction', None, 'Administration', 'Directrice des opérations', 1500),
    ('finance', 'Serge', 'Kalinda', 'finance', 'accountant', 'Administration', 'Responsable financier', 1100),
    ('rh', 'Grâce', 'Mwamba', 'employee', 'hr_manager', 'Administration', 'Responsable des ressources humaines', 1000),
    ('projets', 'Patrick', 'Ilunga', 'project_manager', None, 'CODEGA', 'Chef de projet', 1050),
    ('technique', 'Esther', 'Zawadi', 'project_manager', None, 'CODEGA', 'Responsable technique', 1200),
    ('marketing', 'Joël', 'Safari', 'marketing', 'recruiter', 'CGA DESIGN', 'Responsable marketing', 900),
    ('dev1', 'Nadia', 'Furaha', 'employee', None, 'CODEGA', 'Développeuse', 750),
    ('dev2', 'Olivier', 'Mugisho', 'employee', None, 'CODEGA', 'Développeur', 700),
    ('design', 'Clarisse', 'Neema', 'employee', None, 'CGA DESIGN', 'Designer produit', 680),
    ('reseau', 'Hugo', 'Byamungu', 'employee', None, 'CGA NETWORK', 'Technicien réseau', 620),
    ('formation', 'Divine', 'Amisi', 'employee', None, 'Education & Formation', 'Formatrice', 650),
]


class ErpDemo:
    def __init__(self):
        self.today = timezone.localdate()
        self.created = Counter()

    # ------------------------------------------------------------ helpers
    def day(self, offset):
        return self.today + timedelta(days=offset)

    def workday(self, offset):
        day = self.day(offset)
        return day - timedelta(days=max(0, day.weekday() - 4))

    def at(self, offset, hour=10):
        return timezone.make_aware(datetime.combine(self.day(offset), time(hour)))

    def add(self, model, m2m=None, **values):
        """Validate like a form would, then save."""
        if any(f.name == 'created_by' for f in model._meta.fields):
            values.setdefault('created_by', self.boss)
        item = model(**values)
        item.full_clean()
        item.save()
        for name, items in (m2m or {}).items():
            getattr(item, name).set(items)
        self.created[model._meta.verbose_name_plural] += 1
        return item

    def pdf(self, name, text):
        from reportlab.pdfgen.canvas import Canvas

        buffer = io.BytesIO()
        canvas = Canvas(buffer)
        canvas.drawString(72, 760, f'{MARKER} {text}')
        canvas.drawString(72, 740, 'Document fictif, sans valeur.')
        canvas.save()
        return ContentFile(buffer.getvalue(), name=f'demo-{name}.pdf')

    def picture(self, name, color):
        from PIL import Image, ImageDraw

        image = Image.new('RGB', (320, 160), color)
        ImageDraw.Draw(image).text((130, 74), name.upper(), fill='white')
        buffer = io.BytesIO()
        image.save(buffer, 'PNG')
        return ContentFile(buffer.getvalue(), name=f'demo-{name}.png')

    def run(self):
        for step in (
            self.people,
            self.company,
            self.staff,
            self.projects,
            self.money,
            self.payroll,
            self.commercial,
            self.product_line,
            self.subscriptions,
            self.hiring,
            self.internships,
            self.training,
            self.portfolio,
            self.campaigns,
            self.library,
            self.connections,
            self.site,
            self.books,
        ):
            step()
        return self.created

    # ------------------------------------------------------------ people and company
    def people(self):
        self.users = {}
        for login, first, last, role, extra, *_ in TEAM:
            user = User(
                username=f'demo.{login}',
                first_name=first,
                last_name=last,
                role=role,
                email=f'demo-{login}@example.invalid',
            )
            user.set_unusable_password()
            user.save()
            self.users[login] = user
            self.created[User._meta.verbose_name_plural] += 1
            if extra and (found := Role.objects.filter(slug=extra).first()):
                UserRole.objects.create(user=user, role=found)
        self.boss, self.cfo, self.lead = (self.users[k] for k in ('direction', 'finance', 'projets'))
        self.rh, self.tech, self.marketing = (self.users[k] for k in ('rh', 'technique', 'marketing'))

    def company(self):
        if not CompanyProfile.objects.exists():
            self.add(
                CompanyProfile,
                legal_name=f'{MARKER} Code, Growth Alive',
                trade_name='CGA',
                legal_form='SARL',
                registration_number='DEMO-RCCM',
                email='demo-societe@example.invalid',
                address='Bukavu, RDC',
            )
        self.branches = [
            self.add(
                Branch, name=f'{MARKER} {city}', code=code, city=city, country='RDC', is_headquarters=code == 'DEMO-BKV'
            )
            for city, code in (('Bukavu', 'DEMO-BKV'), ('Goma', 'DEMO-GOM'), ('Kinshasa', 'DEMO-KIN'))
        ]
        self.departments = {
            name: Department.objects.get_or_create(name=name)[0] for name in dict.fromkeys(t[5] for t in TEAM)
        }
        for (login, *_), name in zip(TEAM, (t[5] for t in TEAM)):
            department = self.departments[name]
            if not DepartmentDetail.objects.filter(department=department).exists():
                self.add(
                    DepartmentDetail,
                    department=department,
                    head=self.users[login],
                    branch=self.branches[0],
                    cost_center=f'DEMO-{department.pk:02d}',
                )
        self.positions = {}
        for _, _, _, _, _, name, title, _ in TEAM:
            self.positions[title] = JobPosition.objects.filter(
                title=title, department=self.departments[name]
            ).first() or self.add(
                JobPosition,
                title=title,
                department=self.departments[name],
                headcount=2,
                grade='B',
                description=f'{MARKER} Fiche de poste fictive.',
            )
        for name, department, lead, members in (
            ('Équipe produit', 'CODEGA', 'technique', ('dev1', 'dev2', 'design')),
            ('Équipe terrain', 'CGA NETWORK', 'reseau', ('formation', 'dev2')),
            ('Équipe croissance', 'CGA DESIGN', 'marketing', ('design', 'direction')),
        ):
            self.add(
                Team,
                {'members': [self.users[m] for m in members]},
                name=f'{MARKER} {name}',
                department=self.departments[department],
                lead=self.users[lead],
                purpose='Équipe de démonstration.',
            )
        for summary, before, after in (
            ('Nouvelle agence à Goma', {}, {'agence': 'Goma'}),
            ('Changement de responsable : CODEGA', {'responsable': 'Aline Bahati'}, {'responsable': 'Esther Zawadi'}),
        ):
            organization.record_change('demo', f'{MARKER} {summary}', self.boss, before, after)
        for title, body, state in (
            ('Fermeture de fin d’année', 'Les bureaux ferment du 31 décembre au 2 janvier.', 'published'),
            ('Nouveau processus d’achat', 'Toute dépense de plus de 200 USD demande une approbation.', 'published'),
            ('Séminaire annuel', 'Programme en préparation.', 'draft'),
        ):
            item = self.add(Announcement, title=f'{MARKER} {title}', body=body)
            if state == 'published':
                organization.publish_announcement(item, self.boss)

    def staff(self):
        self.employees = {}
        for i, (login, first, last, _, _, name, title, salary) in enumerate(TEAM):
            manager = (
                None
                if i == 0
                else self.employees[
                    'technique' if login.startswith('dev') and 'technique' in self.employees else 'direction'
                ]
            )
            hired = self.day(-700 + i * 45)
            employee = self.add(
                Employee,
                user=self.users[login],
                first_name=first,
                last_name=last,
                department=self.departments[name],
                position=self.positions[title],
                branch=self.branches[i % 2],
                manager=manager,
                hired_on=hired,
                work_email=f'demo-{login}@example.invalid',
                birth_date=date(1985 + i, 1 + i, 10),
                gender='f' if i % 2 == 0 else 'm',
                created_by=self.rh,
            )
            hr.track_employee(employee, None, self.rh)
            self.employees[login] = employee
            fixed = i >= 9
            contract = self.add(
                EmploymentContract,
                employee=employee,
                contract_type='cdd' if fixed else 'cdi',
                position=self.positions[title],
                start_date=hired,
                end_date=self.day(40 + i * 10) if fixed else None,
                salary=D(salary),
                created_by=self.rh,
            )
            hr.activate_contract(contract, self.rh)
            if i in (3, 6, 7):
                self.add(
                    SalaryRecord,
                    employee=employee,
                    amount=D(salary) * D('1.08'),
                    effective_from=self.day(-150),
                    reason='Augmentation annuelle',
                    created_by=self.rh,
                )
            for offset in range(-28, 1):
                day = self.day(offset)
                if day.weekday() < 5:
                    state = ('present', 'present', 'remote', 'present', 'late', 'present', 'present')[
                        (i * 3 - offset) % 7
                    ]
                    self.add(
                        Attendance,
                        employee=employee,
                        date=day,
                        status=state,
                        created_by=self.rh,
                        check_in=time(9, 20) if state == 'late' else time(8, 5),
                        check_out=time(17, 0),
                    )
            if i < 8:
                review = self.add(
                    PerformanceReview,
                    employee=employee,
                    reviewer=self.boss if i else self.rh,
                    period_start=self.day(-190),
                    period_end=self.day(-10),
                    quality=3 + i % 3,
                    delivery=3 + (i + 1) % 3,
                    teamwork=4,
                    initiative=2 + i % 4,
                    strengths='Travail soigné et bonne communication.',
                    improvements='Documenter davantage.',
                    goals='Prendre en charge un projet complet.',
                    created_by=self.rh,
                )
                if i % 4:
                    hr.submit_review(review, review.reviewer)
                if i % 4 > 1:
                    hr.acknowledge_review(review, employee.user, 'Merci pour cet échange.')
            if i < 4:
                self.add(
                    EmployeeDocument,
                    employee=employee,
                    title=f'{MARKER} Pièce d’identité',
                    kind='id',
                    file=self.pdf(f'piece-{login}', 'Pièce d’identité fictive'),
                    expires_on=self.day(25 + i * 200),
                    created_by=self.rh,
                )
        kinds = [
            LeaveType.objects.filter(name=n).first()
            or self.add(LeaveType, name=n, annual_days=days, is_paid=paid, created_by=self.rh)
            for n, days, paid in (
                ('Congé annuel', 20, True),
                ('Congé maladie', 10, True),
                ('Congé sans solde', 0, False),
            )
        ]
        for login, kind, start, length, decision in (
            ('dev1', 0, -40, 4, 'approve'),
            ('design', 1, -22, 1, 'approve'),
            ('dev2', 0, 12, 6, None),
            ('reseau', 0, 20, 4, None),
            ('formation', 2, 9, 2, 'reject'),
            ('marketing', 0, 33, 9, 'approve'),
        ):
            first = self.workday(start)
            leave = self.add(
                LeaveRequest,
                employee=self.employees[login],
                leave_type=kinds[kind],
                start_date=first,
                end_date=first + timedelta(days=length),
                reason='Demande de démonstration.',
                created_by=self.users[login],
            )
            hr.request_created(leave, self.users[login])
            if decision == 'approve':
                hr.approve_leave(leave, self.rh, 'Bon repos.')
            elif decision:
                hr.reject_leave(leave, self.rh, 'Période de forte activité.')
        hr.start_onboarding(self.employees['formation'], self.rh)
        for task in self.employees['formation'].lifecycle_tasks.all()[:2]:
            hr.complete_task(task, self.rh)

    # ------------------------------------------------------------ projects
    def projects(self):
        """Give the demonstration projects a team, tasks and time."""
        self.clients = list(Client.objects.filter(customer_code__startswith='DEMO-C-').order_by('customer_code'))
        self.project_list = list(Project.objects.filter(project_code__startswith='DEMO-P-').order_by('project_code'))
        for i, client in enumerate(self.clients[:4]):
            self.add(
                ClientDocument,
                client=client,
                title=f'{MARKER} Contrat signé',
                document=self.pdf(f'client-{i}', 'Contrat signé'),
                uploaded_by=self.lead,
            )
        crew = [self.users[k] for k in ('dev1', 'dev2', 'design', 'reseau')]
        steps = [
            ('Cadrer le besoin', 'high'),
            ('Concevoir les écrans', 'medium'),
            ('Développer le module principal', 'critical'),
            ('Relier les données', 'high'),
            ('Tester avec le client', 'medium'),
            ('Former les utilisateurs', 'low'),
        ]
        for i, project in enumerate(self.project_list):
            manager = self.lead if i % 2 else self.tech
            Project.objects.filter(pk=project.pk).update(
                project_manager=manager, priority=('low', 'medium', 'high')[i % 3]
            )
            project.refresh_from_db()
            project.team_members.set(crew[: 2 + i % 3])
            for n, title in enumerate(('Cadrage validé', 'Première version', 'Mise en service')):
                done = n < i % 3
                self.add(
                    ProjectMilestone,
                    project=project,
                    title=f'{MARKER} {title}',
                    due_date=self.day(-20 + n * 30 + i),
                    completed=done,
                    completed_date=self.day(-22 + n * 5) if done else None,
                )
            if i >= 10:
                continue
            finished, previous = 1 + i % 5, None
            for n, (title, priority) in enumerate(steps):
                state = (
                    'done'
                    if n < finished
                    else ('in_progress', 'review', 'todo', 'blocked', 'todo')[(n - finished + i) % 5]
                )
                worker = crew[(i + n) % (2 + i % 3)]
                task = self.add(
                    ProjectTask,
                    project=project,
                    title=f'{MARKER} {title}',
                    priority=priority,
                    assignee=worker,
                    status=state,
                    start_date=self.day(-30 + n * 8),
                    due_date=self.day(-18 + n * 9 + i % 4),
                    estimated_hours=D(8 + n * 4),
                    description='Tâche de démonstration.',
                    created_by=manager,
                )
                if previous:
                    task.depends_on.add(previous)
                work.track_task(task, None, manager)
                previous = task
                if state in ('done', 'in_progress', 'review'):
                    for k in range(2):
                        entry = self.add(
                            TimeEntry,
                            project=project,
                            task=task,
                            user=worker,
                            hours=D(3 + (n + k) % 4),
                            date=self.day(-28 + n * 4 + k),
                            is_billable=k == 0,
                            note='Travail de démonstration',
                            created_by=worker,
                        )
                        if k == 0:
                            work.approve_time(entry, manager)
                if n == 2:
                    comment = self.add(
                        TaskComment, task=task, body='La première version est prête à relire.', created_by=worker
                    )
                    work.commented(comment, worker)
            if i < 4:
                self.add(
                    TaskAttachment,
                    task=task,
                    title=f'{MARKER} Compte rendu',
                    file=self.pdf(f'tache-{i}', 'Compte rendu'),
                    created_by=manager,
                )
                self.add(
                    ProjectDocument,
                    project=project,
                    title=f'{MARKER} Cahier des charges',
                    document=self.pdf(f'projet-{i}', 'Cahier des charges'),
                    uploaded_by=manager,
                )

    # ------------------------------------------------------------ finance and accounting
    def money(self):
        first = subscriptions.add_months(self.today.replace(day=1), -11)
        self.months = [subscriptions.add_months(first, n) for n in range(12)]
        for n, month in enumerate([subscriptions.add_months(first, -1), *self.months]):
            if not ExchangeRate.objects.filter(currency='CDF', valid_from=month).exists():
                self.add(
                    ExchangeRate,
                    currency='CDF',
                    rate=D(2780 + n * 12),
                    valid_from=month,
                    source=f'{MARKER} Taux fictif',
                )
        for month in self.months:
            end = subscriptions.add_months(month, 1) - timedelta(days=1)
            if not Period.objects.filter(start_date__lte=end, end_date__gte=month).exists():
                self.add(Period, name=f'{MARKER} {month:%m/%Y}', start_date=month, end_date=end, created_by=self.cfo)
        self.docs = []
        for text, amount, kind, category, code, when in (
            ('Apport des associés', 40000, 'income', 'capital', '101', first),
            ('Subvention innovation', 12000, 'income', 'grant', '741', self.months[3]),
            ('Emprunt bancaire', 10000, 'income', 'loan', '164', self.months[5]),
            ('Remboursement de l’emprunt', 2500, 'expense', 'loan_repayment', '164', self.months[9]),
        ):
            self.docs.append(
                self.add(
                    Transaction,
                    description=f'{MARKER} {text}',
                    amount=D(amount),
                    paid_amount=D(amount),
                    transaction_type=kind,
                    category=category,
                    ohada_account_code=code,
                    transaction_date=when,
                    paid_date=when,
                    counterparty_name='Tiers fictif',
                    created_by=self.cfo,
                )
            )
        self.docs.append(
            self.add(
                Transaction,
                description=f'{MARKER} Hébergement annuel',
                amount=D(960),
                paid_amount=D(480),
                transaction_type='expense',
                category='supplier_invoice',
                ohada_account_code='628',
                transaction_date=self.months[10],
                paid_date=self.months[10],
                due_date=self.day(20),
                counterparty_name='Hébergeur fictif',
                created_by=self.cfo,
            )
        )
        self.bank = TreasuryAccount.objects.filter(account=account('521')).first() or self.add(
            TreasuryAccount,
            name=f'{MARKER} Banque USD',
            kind='bank',
            account=account('521'),
            bank_name='Banque fictive',
            created_by=self.cfo,
        )
        for name, kind, code in (('Caisse Bukavu', 'cash', '571'), ('Mobile money', 'mobile', '5218')):
            if not TreasuryAccount.objects.filter(account=account(code)).exists():
                self.add(
                    TreasuryAccount, name=f'{MARKER} {name}', kind=kind, account=account(code), created_by=self.cfo
                )
        spending = [
            ('rent', 'Loyer des bureaux', 600),
            ('utilities', 'Internet et électricité', 180),
            ('transport', 'Déplacements clients', 140),
            ('software', 'Licences logicielles', 220),
            ('marketing', 'Campagne en ligne', 160),
            ('equipment', 'Petit matériel', 260),
        ]
        serial = 0
        for n, month in enumerate(self.months):
            limit = min(subscriptions.add_months(month, 1) - timedelta(days=1), self.today)
            accounting.post(
                [accounting.Line(account('571'), debit=D(1800)), accounting.Line(account('521'), credit=D(1800))],
                on=month,
                description=f'{MARKER} Alimentation de la caisse',
                user=self.cfo,
                journal='treasury',
            )
            for k in range(3):
                serial += 1
                project = self.project_list[(n * 3 + k) % len(self.project_list)]
                amount = D(1400 + n * 130 + k * 350)
                issued = min(month + timedelta(days=3 + k * 6), limit)
                due = issued + timedelta(days=30)
                invoice = Invoice(
                    invoice_number=f'DEMO-FACT-H{serial:03d}',
                    client=project.client,
                    project=project,
                    amount=amount,
                    issue_date=issued,
                    due_date=due,
                    status='sent',
                    sent_date=self.at((issued - self.today).days),
                    created_by=self.cfo,
                    notes=f'{MARKER} Facture fictive, sans valeur comptable.',
                )
                Invoice.objects.bulk_create([invoice])  # quiet: the model announces new invoices by e-mail
                InvoiceLineItem.objects.create(
                    invoice=invoice, libelle=f'{MARKER} Prestation {month:%m/%Y}', quantity=1, unit_price=amount
                )
                self.created[Invoice._meta.verbose_name_plural] += 1
                self.docs.append(invoice)
                paid_on = issued + timedelta(days=12 + k * 7)
                share = D('0.5') if k == 2 and n % 4 == 3 else D(1)
                if paid_on <= self.today and not (k == 2 and n % 5 == 4):
                    self.docs.append(
                        self.add(
                            Payment,
                            client=invoice.client,
                            invoice=invoice,
                            amount=amount * share,
                            payment_method=('bank_transfer', 'mobile_money', 'bank_transfer')[k],
                            payment_date=paid_on,
                            reference=f'DEMO-PAY-H{serial:03d}',
                            recorded_by=self.cfo,
                        )
                    )
                elif due < self.today:
                    Invoice.objects.filter(pk=invoice.pk).update(status='overdue')
            for k, (category, text, amount) in enumerate(spending):
                if k < 3 or (n + k) % 2:
                    self.docs.append(
                        self.add(
                            Expense,
                            category=category,
                            description=f'{MARKER} {text} {month:%m/%Y}',
                            amount=D(amount + n * 5),
                            expense_date=min(month + timedelta(days=4 + k * 3), limit),
                            project=self.project_list[n % len(self.project_list)] if category == 'transport' else None,
                            recorded_by=self.cfo,
                        )
                    )
        for month in self.months[-7:-1]:
            end = subscriptions.add_months(month, 1)
            income = sum(p.amount for p in Payment.objects.filter(payment_date__gte=month, payment_date__lt=end))
            spent = sum(e.amount for e in Expense.objects.filter(expense_date__gte=month, expense_date__lt=end))
            if not FinancialReport.objects.filter(month=month).exists():
                self.add(
                    FinancialReport,
                    month=month,
                    total_revenue=income,
                    total_expenses=spent,
                    net_profit=income - spent,
                    notes=f'{MARKER} Rapport fictif.',
                    generated_by=self.cfo,
                )

        suppliers = [
            self.add(
                Supplier, name=f'{MARKER} {name}', email=f'demo-fournisseur-{i}@example.invalid', created_by=self.cfo
            )
            for i, name in enumerate(('Papeterie du Lac', 'Énergie Kivu', 'Matériel Pro', 'Imprimerie Centrale'))
        ]
        for i, (code, text, amount, state) in enumerate(
            (
                ('624', 'Entretien des locaux', 240, 'paid'),
                ('625', 'Affiches et supports', 380, 'paid'),
                ('244', 'Ordinateurs portables', 2400, 'partial'),
                ('633', 'Formation du personnel', 650, 'approved'),
                ('632', 'Conseil juridique', 500, 'pending'),
                ('628', 'Consommables', 120, 'pending'),
                ('625', 'Panneau publicitaire', 900, 'rejected'),
                ('624', 'Réparation du groupe', 310, 'draft'),
            )
        ):
            bill = self.add(
                SupplierBill,
                supplier=suppliers[i % 4],
                bill_number=f'DEMO-FF-{i + 1:03d}',
                description=f'{MARKER} {text}',
                expense_account=account(code),
                amount=D(amount),
                bill_date=self.day(-75 + i * 9),
                due_date=self.day(-45 + i * 9),
                department=self.departments['Administration'],
                created_by=self.cfo,
            )
            if state != 'draft':
                accounting.submit(bill, self.cfo)
            if state == 'rejected':
                accounting.reject_bill(bill, self.boss, 'Montant non prévu au budget.')
            if state in ('paid', 'partial', 'approved'):
                accounting.approve_bill(bill, self.boss)
            if state in ('paid', 'partial'):
                accounting.pay_bill(
                    bill,
                    self.cfo,
                    self.bank,
                    amount if state == 'paid' else amount // 2,
                    bill.bill_date + timedelta(days=10),
                    f'DEMO-VIR-{i + 1}',
                )
        year = date(self.today.year, 1, 1)
        for name, state, lines, scope in (
            (
                'Budget de fonctionnement',
                'approved',
                (('622', 7500), ('628', 2500), ('618', 2000), ('661', 45000)),
                {'department': self.departments['Administration']},
            ),
            (
                'Budget marketing',
                'pending',
                (('625', 3000), ('632', 1200)),
                {'department': self.departments['CGA DESIGN']},
            ),
            ('Budget projet pilote', 'draft', (('618', 600), ('632', 1500)), {'project': self.project_list[0]}),
        ):
            budget = self.add(
                Budget,
                name=f'{MARKER} {name} {year.year}',
                start_date=year,
                end_date=date(year.year, 12, 31),
                created_by=self.cfo,
                **scope,
            )
            for code, amount in lines:
                self.add(BudgetLine, budget=budget, account=account(code), amount=D(amount))
            if state != 'draft':
                accounting.submit(budget, self.cfo)
            if state == 'approved':
                accounting.approve_budget(budget, self.boss, 'Conforme au plan annuel.')

    def payroll(self):
        for n, month in enumerate(self.months[-4:]):
            if PayrollRun.objects.filter(month=month).exists():
                continue
            run = self.add(PayrollRun, month=month, created_by=self.cfo)
            end = subscriptions.add_months(month, 1) - timedelta(days=1)
            for employee in self.employees.values():
                salary = SalaryRecord.current(employee, end)
                if salary:
                    self.add(
                        Payslip,
                        payroll=run,
                        employee=employee,
                        base_salary=salary.amount,
                        bonuses=D(50 if n == 2 else 0),
                        social=accounting.money(salary.amount * D('0.05')),
                        tax=accounting.money(salary.amount * D('0.08')),
                    )
            if n < 3:
                accounting.submit(run, self.cfo)
                accounting.approve_payroll(run, self.boss)
                accounting.pay_payroll(run, self.cfo, self.bank, end)

    # ------------------------------------------------------------ commercial
    def commercial(self):
        owners = [self.marketing, self.lead, self.boss]
        firms = [
            self.add(
                Organization,
                name=f'{MARKER} {name}',
                industry=industry,
                city=city,
                country='RDC',
                owner=owners[i % 3],
                client=self.clients[i] if i < 4 else None,
            )
            for i, (name, industry, city) in enumerate(
                (
                    ('Coopérative Kivu Café', 'Agriculture', 'Bukavu'),
                    ('Clinique Espoir', 'Santé', 'Goma'),
                    ('Lycée Horizon', 'Éducation', 'Bukavu'),
                    ('Trans Lac Express', 'Transport', 'Goma'),
                    ('Hôtel Belle Vue', 'Tourisme', 'Bukavu'),
                    ('Micro Crédit Plus', 'Finance', 'Kinshasa'),
                    ('Radio Voix du Lac', 'Médias', 'Bukavu'),
                    ('Université des Collines', 'Éducation', 'Butembo'),
                )
            )
        ]
        for i, firm in enumerate(firms):
            self.add(
                ContactPerson,
                organization=firm,
                client=firm.client,
                full_name=f'Contact fictif {i + 1:02d}',
                is_primary=True,
                role=('Directeur', 'Gérante', 'Responsable informatique')[i % 3],
                email=f'demo-crm-{i + 1}@example.invalid',
            )
        leads = []
        for i in range(14):
            state = ('new', 'contacted', 'qualified', 'new', 'lost')[i % 5]
            lead = self.add(
                Lead,
                name=f'Prospect fictif {i + 1:02d}',
                company=firms[i % 8].name if i % 3 else '',
                email=f'demo-prospect-{i + 1}@example.invalid',
                interest=('Site web', 'Application mobile', 'ERP', 'Formation')[i % 4],
                source=('website', 'referral', 'event', 'social', 'direct')[i % 5],
                owner=owners[i % 3],
                message=f'{MARKER} Demande fictive.',
                status='new' if state == 'lost' else state,
            )
            if state == 'lost':
                crm.lose_lead(lead, owners[i % 3], 'Budget insuffisant')
            leads.append(lead)
        for lead in leads[2:13:5]:
            crm.convert_lead(lead, self.marketing, f'{MARKER} Projet pour {lead.name}', D(3500), self.day(35))
        for i, firm in enumerate(firms * 2):
            stage = ('qualification', 'needs', 'proposal', 'negotiation', 'won', 'lost')[i % 6]
            deal = self.add(
                Opportunity,
                title=f'{MARKER} {("Site", "ERP", "Application", "Réseau")[i % 4]} — {firm.name[7:]}',
                organization=firm,
                client=firm.client,
                amount=D(1800 + i * 650),
                probability=(20, 35, 55, 75, 90, 10)[i % 6],
                expected_close=self.day(-10 + i * 8),
                owner=owners[i % 3],
                description='Affaire de démonstration.',
            )
            if stage == 'won':
                crm.win(deal, self.boss)
            elif stage == 'lost':
                crm.lose(deal, self.marketing, 'Concurrent retenu')
            elif stage != 'qualification':
                crm.move_opportunity(deal, stage, self.marketing)
            self.add(
                Interaction,
                kind=('call', 'meeting', 'email', 'visit')[i % 4],
                subject=f'{MARKER} Échange avec {firm.name[7:]}',
                status='done' if i % 4 else 'planned',
                occurred_at=self.at(-i * 3 if i % 4 else 5 + i),
                organization=firm,
                opportunity=deal,
                summary='Point sur le besoin et le calendrier.',
            )
            self.add(
                FollowUp,
                subject=f'{MARKER} Relancer {firm.name[7:]}',
                due_date=self.day(-4 + i * 2),
                assignee=owners[i % 3],
                opportunity=deal,
                status='done' if i % 5 == 0 else 'todo',
            )
            if stage in ('proposal', 'negotiation', 'won'):
                proposal = self.add(
                    Proposal,
                    opportunity=deal,
                    title=f'{MARKER} Proposition {i + 1:02d}',
                    amount=deal.amount,
                    valid_until=self.day(30),
                    document=self.pdf(f'proposition-{i}', 'Proposition commerciale'),
                )
                crm.send_proposal(proposal, self.marketing)
                if stage != 'proposal':
                    crm.answer_proposal(proposal, self.marketing, True)
            if stage == 'won':
                contract = self.add(
                    Contract,
                    client=deal.client,
                    opportunity=deal,
                    reference=f'DEMO-CT-{i + 1:03d}',
                    value=deal.amount,
                    title=f'{MARKER} Contrat {firm.name[7:]}',
                    start_date=self.day(-60 + i),
                    end_date=self.day(20 + i * 30),
                )
                crm.activate_contract(contract, self.boss, self.day(-62 + i))
        for i, kind in enumerate(('technical', 'academic', 'commercial')):
            self.add(
                Partnership,
                organization=firms[5 + i],
                kind=kind,
                title=f'{MARKER} Partenariat {firms[5 + i].name[7:]}',
                status=('active', 'discussion', 'active')[i],
                start_date=self.day(-90),
                end_date=self.day(275),
                owner=self.boss,
            )

    # ------------------------------------------------------------ products and subscriptions
    def product_line(self):
        self.products = []
        for i, (name, entity, stage, tagline) in enumerate(
            (
                ('GestStock', 'cga', 'production', 'Le stock des petits commerces'),
                ('ÉcolePlus', 'separate', 'production', 'La vie scolaire en un seul endroit'),
                ('AgriData', 'cga', 'testing', 'Les données des coopératives'),
                ('SantéSuivi', 'cga', 'development', 'Le suivi des patients'),
            )
        ):
            product = self.add(
                Product,
                name=f'{MARKER} {name}',
                slug=f'demo-produit-{i + 1}',
                tagline=tagline,
                lifecycle=stage,
                legal_entity=entity,
                entity_name='Entité fictive' if entity == 'separate' else '',
                owner=self.boss,
                tech_lead=self.tech,
                description='Produit de démonstration.',
                launched_on=self.day(-200 + i * 20) if stage == 'production' else None,
            )
            for n, version in enumerate(('1.0.0', '1.1.0', '1.2.0')):
                release = self.add(
                    Release,
                    product=product,
                    version=version,
                    title=f'Version {version}',
                    notes='Corrections et améliorations.',
                    planned_for=self.day(-60 + n * 40),
                )
                if n == 0 or (n == 1 and stage == 'production'):
                    products.start_testing(release, self.tech)
                    products.publish_release(release, self.tech)
                elif n == 1:
                    products.start_testing(release, self.tech)
            for n, kind in enumerate(('development', 'staging', 'production')):
                self.add(
                    Environment,
                    product=product,
                    kind=kind,
                    hosting='Serveur fictif',
                    checked_at=timezone.now(),
                    health=('healthy', 'degraded', 'unknown')[i % 3] if n else 'healthy',
                )
            self.add(
                Maintenance,
                product=product,
                kind=('preventive', 'corrective', 'security', 'incident')[i],
                title=f'{MARKER} Maintenance {name}',
                status=('scheduled', 'completed', 'in_progress', 'completed')[i],
                starts_at=self.at((6, -12, 0, -30)[i], 8),
                ends_at=self.at((6, -12, 0, -30)[i], 12),
                responsible=self.tech,
            )
            self.products.append(product)

    def subscriptions(self):
        stock, school = self.products[:2]
        plans = [
            self.add(
                Plan,
                product=p,
                name=f'{MARKER} {name}',
                billing_model=model,
                price=D(price),
                interval_months=months,
                unit_label=unit,
                trial_days=trial,
                payment_days=15,
            )
            for p, name, model, price, months, unit, trial in (
                (stock, 'Essentiel', 'flat', '45', 1, '', 0),
                (stock, 'Équipe', 'per_unit', '12', 1, 'utilisateur', 0),
                (stock, 'Découverte', 'flat', '30', 1, '', 14),
                (school, 'École', 'per_unit', '0.60', 1, 'élève', 0),
                (school, 'Messages', 'usage', '0.02', 1, 'message', 0),
            )
        ]
        for i in range(12):
            plan = plans[(0, 1, 3, 0, 4, 1, 3, 2, 0, 1, 3, 2)[i]]
            customer = self.add(
                Customer,
                product=plan.product,
                name=f'{MARKER} Abonné {i + 1:02d}',
                client=self.clients[i],
                email=f'demo-abonne-{i + 1}@example.invalid',
                external_reference=f'DEMO-{i + 1:03d}',
            )
            trial = plan.trial_days > 0
            start = self.day(-5) if trial else subscriptions.add_months(self.today, -(2 + i % 5)) - timedelta(days=i)
            item = self.add(
                Subscription,
                customer=customer,
                plan=plan,
                start_date=start,
                quantity={'utilisateur': 5 + i, 'élève': 180 + i * 25}.get(plan.unit_label, 1),
            )
            if i == 11:
                continue  # one stays a draft
            subscriptions.activate(item, self.cfo)
            if plan.billing_model == 'usage':
                for n in range(8):
                    self.add(
                        UsageRecord,
                        subscription=item,
                        date=min(start + timedelta(days=n * 9), self.today),
                        quantity=D(900 + n * 70),
                    )
            while not trial and item.period_end < self.today:
                subscriptions.renew(item, self.cfo)
                item.refresh_from_db()
            if i == 5:
                subscriptions.cancel(item, self.cfo, 'Fin d’activité')
            if i == 8:
                subscriptions.suspend(item, self.cfo, 'Pause demandée')
            self._date_and_pay(item, unpaid=i in (3, 9))

    def _date_and_pay(self, item, unpaid):
        """The services bill today; the demonstration spreads the same invoices over the past months."""
        for bill in item.invoices.exclude(status='cancelled').order_by('period_start'):
            issued = min(bill.period_end if item.plan.billing_model == 'usage' else bill.period_start, self.today)
            due = issued + timedelta(days=item.plan.payment_days)
            SubscriptionInvoice.objects.filter(pk=bill.pk).update(issued_on=issued, due_date=due)
            if bill.finance_invoice_id:
                Invoice.objects.filter(pk=bill.finance_invoice_id).update(issue_date=issued, due_date=due)
                self.docs.append(bill.finance_invoice)
            paid_on = issued + timedelta(days=6)
            last = bill.period_end >= self.today
            if bill.status == 'open' and paid_on <= self.today and not (unpaid and last):
                subscriptions.record_payment(
                    bill, self.cfo, bill.amount, 'mobile_money', paid_on, f'DEMO-ABO-{bill.pk}'
                )
                bill.refresh_from_db()
                payment = bill.payments.first()
                if payment and payment.finance_payment_id:
                    self.docs.append(payment.finance_payment)
            elif bill.status == 'open' and due < self.today:
                Subscription.objects.filter(pk=item.pk, status='active').update(status='past_due')
                subscriptions.log(item, 'Facture échue impayée')
                if bill.finance_invoice_id:
                    Invoice.objects.filter(pk=bill.finance_invoice_id).update(status='overdue')

    # ------------------------------------------------------------ recruitment and internships
    def hiring(self):
        listings = list(JobListing.objects.filter(slug__startswith='demo-emploi-').order_by('slug'))
        self.add(JobCategory, {'listings': listings[:6]}, name=f'{MARKER} Technologie', created_by=self.rh)
        self.add(JobCategory, {'listings': listings[6:]}, name=f'{MARKER} Fonctions support', created_by=self.rh)
        S = recruitment.Stage
        stages = [
            S.SUBMITTED,
            S.REVIEW,
            S.SHORTLISTED,
            S.INTERVIEW_SCHEDULED,
            S.INTERVIEWED,
            S.SELECTED,
            S.OFFER_SENT,
            S.ACCEPTED,
            S.REJECTED,
            S.SUBMITTED,
            S.REVIEW,
            S.INTERVIEWED,
        ]
        position = self.positions['Développeur']
        for i, stage in enumerate(stages):
            listing = listings[i % 4]
            application = JobApplication(
                email=f'demo-emploi-{i + 1:02d}@example.invalid',
                full_name=f'Candidat Fictif {i + 1:02d}',
                application_type='job',
                desired_position=listing.title,
                status='new',
                consent=True,
                cover_letter=f'{MARKER} Motivation fictive.',
                skills='Python, Django',
            )
            JobApplication.objects.bulk_create([application])
            self.created[JobApplication._meta.verbose_name_plural] += 1
            candidacy = recruitment.ensure_candidacy(application)
            type(candidacy).objects.filter(pk=candidacy.pk).update(recruiter=self.rh, rating=2 + i % 4)
            self.add(
                CandidateNote,
                candidacy=candidacy,
                body=f'{MARKER} Profil intéressant, à approfondir.',
                created_by=self.rh,
            )
            if stage == S.REJECTED:
                recruitment.reject(candidacy, self.rh, 'Expérience insuffisante')
                continue
            if stage in (S.REVIEW, S.SHORTLISTED):
                recruitment.advance(candidacy, stage, self.rh)
            if stage in (S.INTERVIEW_SCHEDULED, S.INTERVIEWED, S.SELECTED, S.OFFER_SENT, S.ACCEPTED):
                past = stage != S.INTERVIEW_SCHEDULED
                interview = self.add(
                    Interview,
                    {'interviewers': [self.tech, self.rh]},
                    candidacy=candidacy,
                    mode='onsite',
                    scheduled_at=self.at(-8 - i if past else 4),
                    location='Bureau de Bukavu',
                    created_by=self.rh,
                )
                recruitment.interview_saved(interview, self.rh, True)
                recruitment.invite_interviewers(interview, [self.tech, self.rh])
                if past:
                    self.add(
                        InterviewEvaluation,
                        interview=interview,
                        evaluator=self.tech,
                        technical=4,
                        communication=3 + i % 3,
                        motivation=4,
                        advice='hire',
                        comments='Bonne maîtrise technique.',
                        created_by=self.tech,
                    )
                    interview.refresh_from_db()
                    recruitment.complete_interview(interview, self.rh)
            candidacy.refresh_from_db()
            if stage in (S.SELECTED, S.OFFER_SENT, S.ACCEPTED):
                recruitment.advance(candidacy, S.SELECTED, self.rh)
                offer = self.add(
                    JobOffer,
                    candidacy=candidacy,
                    position=position,
                    salary=D(700),
                    start_date=self.day(30),
                    expires_on=self.day(15),
                    terms='Période d’essai de trois mois.',
                    created_by=self.rh,
                )
                recruitment.submit_offer(offer, self.rh)
                if stage != S.SELECTED:
                    recruitment.approve_offer(offer, self.boss)
                    offer = JobOffer.objects.get(pk=offer.pk)
                    recruitment.send_offer(offer, self.rh)
                if stage == S.ACCEPTED:
                    recruitment.respond(offer, True, 'Avec plaisir.')

    def internships(self):
        mentors = [
            self.add(
                Mentor,
                user=self.users[k],
                department=self.departments[d],
                title='Encadrant',
                expertise=e,
                bio=f'{MARKER} Mentor fictif.',
            )
            for k, d, e in (('technique', 'CODEGA', 'Développement'), ('design', 'CGA DESIGN', 'Design'))
        ]
        interns = list(Intern.objects.filter(slug__startswith='demo-stagiaire-').order_by('slug'))
        cohort = self.add(
            InternshipCohort,
            name=f'{MARKER} Cohorte en cours',
            department=self.departments['CODEGA'],
            coordinator=self.rh,
            start_date=self.day(-25),
            end_date=self.day(75),
            capacity=12,
            status='in_progress',
            objectives='Découvrir le métier.',
        )
        past = self.add(
            InternshipCohort,
            name=f'{MARKER} Cohorte précédente',
            department=self.departments['CGA DESIGN'],
            coordinator=self.rh,
            start_date=self.day(-150),
            end_date=self.day(-40),
            capacity=8,
            status='completed',
        )
        for i, intern in enumerate(interns):
            finished = i >= 9
            values = {'mentor': mentors[i % 2]}
            if finished:
                values |= {
                    'start_date': self.day(-150),
                    'end_date': self.day(-40),
                    'status': 'completed',
                    'completion_percentage': 100,
                }
            Intern.objects.filter(pk=intern.pk).update(**values)
            intern.refresh_from_db()
            self.add(CohortMember, cohort=past if finished else cohort, intern=intern, role='Stagiaire')
            for n in range(2):
                monday = (intern.start_date if finished else self.day(-14 + n * 7)) + timedelta(
                    days=n * 7 if finished else 0
                )
                monday -= timedelta(days=monday.weekday())
                self.add(
                    WeeklyReport,
                    intern=intern,
                    week_start=monday,
                    week_end=monday + timedelta(days=4),
                    submitted_at=self.at(-3),
                    summary=f'{MARKER} Semaine {n + 1} : prise en main et premiers livrables.',
                    attendance_days=D(5 - n),
                    next_steps='Continuer le prototype.',
                    mentor_feedback='Bon rythme.' if n == 0 else '',
                )
            self.add(
                Evaluation,
                intern=intern,
                mentor=intern.mentor,
                title='Évaluation finale' if finished else 'Point intermédiaire',
                technical_score=60 + i * 3,
                communication_score=65 + i * 2,
                autonomy_score=58 + i * 3,
                is_final=finished,
                feedback='Progression régulière.',
                recommendation='À encourager.',
            )
            self.add(
                Remark,
                intern=intern,
                author=intern.mentor.user,
                content=f'{MARKER} Participe activement aux réunions.',
                is_private=i % 2 == 0,
            )
            if finished:
                self.add(Certificate, intern=intern, issue_date=self.day(-38), authorized_signature='Direction fictive')
            else:
                for offset in range(-9, 1):
                    if self.day(offset).weekday() < 5:
                        self.add(
                            InternAttendance,
                            intern=intern,
                            date=self.day(offset),
                            status=('present', 'present', 'late', 'remote', 'present', 'absent')[(i - offset) % 6],
                        )

    # ------------------------------------------------------------ training and startups
    def training(self):
        teacher = self.add(
            Instructor,
            user=self.users['formation'],
            full_name='Divine Amisi',
            email='demo-formation@example.invalid',
            expertise='Pédagogie',
        )
        helper = self.add(
            Instructor,
            full_name='Formateur Fictif',
            email='demo-formateur@example.invalid',
            expertise='Développement web',
        )
        template = self.add(
            CertificateTemplate,
            name=f'{MARKER} Modèle',
            signatory_name='Direction fictive',
            signatory_title='Direction',
            is_default=not CertificateTemplate.objects.filter(is_default=True).exists(),
        )
        people = [
            self.add(
                Participant,
                full_name=f'Participant Fictif {i + 1:02d}',
                email=f'demo-participant-{i + 1:02d}@example.invalid',
                organization=f'{MARKER} Organisation',
            )
            for i in range(18)
        ]
        for i, (title, level) in enumerate(
            (
                ('Développement web', 'beginner'),
                ('Bureautique avancée', 'intermediate'),
                ('Analyse de données', 'advanced'),
            )
        ):
            program = self.add(
                Program,
                title=f'{MARKER} {title}',
                slug=f'demo-programme-{i + 1}',
                summary='Programme de démonstration.',
                level=level,
                is_public=True,
                description='Formation pratique en petits groupes.',
                objectives='Comprendre les bases\nRéaliser un projet\nPrésenter son travail',
            )
            courses = [
                self.add(
                    Course,
                    program=program,
                    title=name,
                    order=n + 1,
                    hours=12 + n * 4,
                    description='Module de démonstration.',
                )
                for n, name in enumerate(('Fondamentaux', 'Pratique guidée', 'Projet final'))
            ]
            self.add(
                TrainingResource,
                course=courses[0],
                title=f'{MARKER} Support de cours',
                file=self.pdf(f'cours-{i}', 'Support de cours'),
            )
            for label, start, end, state in (
                ('Session passée', -120, -30, 'completed'),
                ('Session à venir', 21, 80, 'open'),
            ):
                cohort = self.add(
                    TrainingCohort,
                    {'instructors': [teacher, helper]},
                    program=program,
                    name=f'{MARKER} {label} {i + 1}',
                    start_date=self.day(start),
                    end_date=self.day(end),
                    capacity=15,
                    price=D(120 + i * 40),
                    status=state,
                    mode=('onsite', 'hybrid', 'online')[i],
                    location='Bukavu',
                )
                exams = (
                    [
                        self.add(
                            Assessment,
                            cohort=cohort,
                            course=courses[n],
                            title=t,
                            kind=k,
                            date=self.day(end - 10 + n),
                            max_score=D(20),
                            weight=w,
                        )
                        for n, (t, k, w) in enumerate((('Contrôle', 'quiz', 1), ('Projet', 'project', 2)))
                    ]
                    if state == 'completed'
                    else []
                )
                for n, person in enumerate(people[i * 6 : i * 6 + 6]):
                    entry = self.add(
                        Enrollment, cohort=cohort, participant=person, motivation='Progresser dans mon métier.'
                    )
                    if state == 'open' and n > 3:
                        continue
                    training.confirm(entry, self.rh)
                    if state == 'completed':
                        Enrollment.objects.filter(pk=entry.pk).update(attendance_percent=60 if n == 5 else 82 + n * 3)
                        entry.refresh_from_db()
                        for k, exam in enumerate(exams):
                            self.add(
                                AssessmentResult,
                                assessment=exam,
                                enrollment=entry,
                                score=D(7 if n == 4 else 12 + (n + k) % 7),
                            )
                        training.decide(entry, self.rh)
                        if entry.status == 'completed':
                            training.issue(entry, self.rh, template)

    def portfolio(self):
        cohort = self.add(
            Cohort,
            name=f'{MARKER} Promotion {self.today.year}',
            program_type='incubation',
            start_date=self.day(-240),
            end_date=self.day(120),
        )
        for i, (name, sector, stage, health) in enumerate(
            (
                ('Mboga Market', 'Agroalimentaire', 'early_traction', 'on_track'),
                ('Kivu Solar', 'Énergie', 'mvp', 'at_risk'),
                ('Somo App', 'Éducation', 'growth', 'on_track'),
                ('Afya Lien', 'Santé', 'idea', 'critical'),
            )
        ):
            startup = self.add(
                Startup,
                name=f'{MARKER} {name}',
                slug=f'demo-startup-{i + 1}',
                tagline='Jeune entreprise fictive',
                sector=sector,
                stage=stage,
                status='incubating',
                health=health,
                cohort=cohort,
                joined_date=self.day(-230),
                city='Bukavu',
                country='RDC',
                team_size=3 + i,
                equity_percent=D(5 + i),
                cga_investment=D(1500 * (i + 1)),
                manager=self.boss,
            )
            for n in range(2):
                self.add(
                    Founder,
                    startup=startup,
                    full_name=f'Fondateur Fictif {i * 2 + n + 1}',
                    role=('CEO', 'CTO')[n],
                    is_primary=n == 0,
                    email=f'demo-fondateur-{i * 2 + n + 1}@example.invalid',
                    equity_percent=D(60 - n * 25),
                )
            for n, month in enumerate(self.months[-8:]):
                self.add(
                    StartupKPI,
                    startup=startup,
                    period=month,
                    revenue=D(300 + n * 120 * (i + 1)),
                    expenses=D(500 + n * 40),
                    headcount=3 + i,
                    cash_balance=D(6000 - n * 250 + i * 300),
                    customers=10 + n * 6 * (i + 1),
                    active_users=40 + n * 25 * (i + 1),
                )
            self.add(
                FundingRound,
                startup=startup,
                round_type=('cga', 'grant', 'seed', 'pre_seed')[i],
                investor='Investisseur fictif',
                amount=D(5000 + i * 7000),
                date=self.day(-90 + i * 40),
                status=('closed', 'closed', 'in_progress', 'planned')[i],
            )
            for n, title in enumerate(('Étude de marché', 'Premier client payant', 'Équipe complète')):
                self.add(
                    StartupMilestone,
                    startup=startup,
                    title=f'{MARKER} {title}',
                    due_date=self.day(-60 + n * 45),
                    status=('done', 'in_progress', 'todo')[n],
                    completed_date=self.day(-62) if n == 0 else None,
                )
            for n in range(2):
                self.add(
                    MentoringSession,
                    startup=startup,
                    mentor=self.tech if n else self.boss,
                    date=self.day(-30 + n * 14 + i),
                    duration_minutes=60,
                    topic=f'{MARKER} Point de suivi',
                    notes='Revue des chiffres et des priorités.',
                    next_session=self.day(10 + i),
                )

    # ------------------------------------------------------------ communication, documents, integrations
    def campaigns(self):
        subscribers = [
            self.add(
                NewsletterSubscription,
                email=f'demo-lecteur-{i + 1:02d}@example.invalid',
                name=f'Lecteur Fictif {i + 1:02d}',
                source=('newsletter_form', 'website_contact', 'quote_request')[i % 3],
                status='unsubscribed' if i % 9 == 8 else 'pending' if i % 9 == 7 else 'active',
                confirmed_at=None if i % 9 == 7 else self.at(-60 + i),
            )
            for i in range(24)
        ]
        for person in subscribers:
            if person.status == 'unsubscribed':
                self.add(NewsletterUnsubscribe, subscription=person, email=person.email, reason='Trop de messages')
        active = [p for p in subscribers if p.status == 'active']
        audience = self.add(
            Audience,
            {'members': active[:12]},
            name=f'{MARKER} Clients fidèles',
            description='Audience fictive',
            created_by=self.marketing,
        )
        html = '<h2>Des nouvelles de CGA</h2><p>Contenu de démonstration.</p>'
        self.add(
            MessageTemplate,
            name=f'{MARKER} Lettre mensuelle',
            subject='Les nouvelles du mois',
            content_html=html,
            created_by=self.marketing,
        )
        for n, state in enumerate(('sent', 'sent', 'draft')):
            letter = self.add(
                Newsletter,
                title=f'{MARKER} Lettre {n + 1}',
                subject='Les nouvelles du mois',
                content_html=html,
                status='draft',
                created_by=self.marketing,
            )
            set_target(letter, self.marketing, [audience])
            if state == 'sent':
                NewsletterLog.objects.bulk_create(
                    [
                        NewsletterLog(
                            newsletter=letter, subscriber=p, email=p.email, status='bounced' if k == 5 else 'success'
                        )
                        for k, p in enumerate(active[:12])
                    ]
                )
                Newsletter.objects.filter(pk=letter.pk).update(
                    status='sent', sent_at=self.at(-50 + n * 28), recipient_count=12, sent_count=11, bounced_count=1
                )
        self.add(
            Suppression,
            email='demo-lecteur-06@example.invalid',
            reason='bounce',
            detail='Adresse fictive',
            created_by=self.marketing,
        )

    def library(self):
        for name, approval, titles in (
            (
                'Procédures',
                True,
                (
                    ('Procédure d’achat', 'approved'),
                    ('Charte informatique', 'pending'),
                    ('Accueil des stagiaires', 'rejected'),
                ),
            ),
            ('Modèles', False, (('Modèle de devis', 'approved'), ('Modèle de compte rendu', 'approved'))),
        ):
            category = self.add(
                DocumentCategory, name=f'{MARKER} {name}', requires_approval=approval, created_by=self.rh
            )
            for n, (title, state) in enumerate(titles):
                document = self.add(
                    Document,
                    title=f'{MARKER} {title}',
                    category=category,
                    owner=self.rh,
                    visibility='company',
                    expires_on=self.day(20 + n * 120),
                    created_by=self.rh,
                )
                version = DocumentVersion(
                    document=document, note='Première version', file=self.pdf(f'document-{document.pk}', title)
                )
                library.add_version(version, self.rh)
                version.save()
                self.created[DocumentVersion._meta.verbose_name_plural] += 1
                document.refresh_from_db()
                if approval:
                    library.submit(document, self.rh)
                    if state == 'approved':
                        library.approve(document, self.boss)
                    elif state == 'rejected':
                        library.reject(document, self.boss, 'Compléter la partie sécurité.')

    def connections(self):
        for i, (name, scopes) in enumerate(
            (('Application GestStock', ['products:read', 'subscriptions:read']), ('Site partenaire', ['leads:write']))
        ):
            client = self.add(
                ApiClient,
                name=f'{MARKER} {name}',
                product=self.products[0] if i == 0 else None,
                owner=self.tech,
                scopes=scopes,
            )
            key, _ = ApiKey.issue(client, 'Clé de démonstration', self.tech, None)
            ApiKey.objects.filter(pk=key.pk).update(
                revoked_at=timezone.now()
            )  # nobody knows it: it must not work either
            for n in range(30):
                log = ApiRequestLog.objects.create(
                    client=client,
                    method='GET' if i == 0 else 'POST',
                    duration_ms=25 + n * 7 % 90,
                    path='/api/v1/products/' if i == 0 else '/api/v1/leads/',
                    status=429 if n == 11 else 200,
                )
                ApiRequestLog.objects.filter(pk=log.pk).update(created_at=self.at(-n // 3, 8 + n % 9))
        endpoint = self.add(
            WebhookEndpoint,
            name=f'{MARKER} Récepteur',
            url='https://webhook.example.invalid/cga',
            events=['invoice.paid', 'release.published'],
            is_active=False,
        )
        for n, state in enumerate(('delivered', 'delivered', 'failed')):
            WebhookDelivery.objects.create(
                endpoint=endpoint,
                event='invoice.paid',
                payload={'demo': n},
                status=state,
                attempts=1 + n,
                response_status=500 if state == 'failed' else 200,
                delivered_at=self.at(-n) if state == 'delivered' else None,
            )
        for name, purpose, health in (
            ('Messagerie', 'Envoi des e-mails', 'healthy'),
            ('Mobile money', 'Paiements', 'degraded'),
            ('Sauvegarde externe', 'Copies', 'unknown'),
        ):
            self.add(
                Integration,
                name=f'{MARKER} {name}',
                purpose=purpose,
                health=health,
                checked_at=timezone.now(),
                is_active=False,
            )

    # ------------------------------------------------------------ site and dashboard
    def site(self):
        for i in range(6):
            self.add(
                Testimonial,
                client_name=f'{MARKER} Client {i + 1}',
                client_company='Organisation fictive',
                client_position='Responsable',
                testimonial='Une équipe à l’écoute et un outil utilisé chaque jour. (Témoignage fictif)',
                rating=4 + i % 2,
                is_featured=i < 3,
            )
        for i, color in enumerate(('#0f766e', '#b45309', '#1d4ed8', '#7c3aed')):
            self.add(
                Partner,
                name=f'{MARKER} Partenaire {i + 1}',
                logo=self.picture(f'partenaire-{i + 1}', color),
                description='Partenaire fictif.',
                order=100 + i,
            )
        for i, title in enumerate(('Prix de l’innovation locale', 'Meilleure équipe numérique')):
            self.add(
                Award,
                title=f'{MARKER} {title}',
                organization='Jury fictif',
                award_date=self.day(-200 + i * 90),
                amount=D(1000),
                category='Innovation',
            )
        pages, places = (
            ['/', '/services/', '/portfolio/', '/careers/jobs/', '/contact/', '/training/'],
            [('RD Congo', 'CD'), ('Rwanda', 'RW'), ('France', 'FR'), ('Belgique', 'BE')],
        )
        visits = [
            Visite(
                session_key=f'demo-{n // 3:05d}',
                page_url=pages[(n * 7) % 6],
                country=places[(n * n) % 7 % 4][0],
                country_code=places[(n * n) % 7 % 4][1],
            )
            for n in range(420)
        ]
        Visite.objects.bulk_create(visits)
        stamps = [timezone.now() - timedelta(days=int((n / 420) ** 1.4 * 59), hours=n % 12) for n in range(420)]
        for visit, stamp in zip(visits, stamps):
            visit.date_visite = stamp
        Visite.objects.bulk_update(visits, ['date_visite'], batch_size=200)
        self.created[Visite._meta.verbose_name_plural] += len(visits)
        for n, (subject, people) in enumerate(
            (
                ('Planning de la semaine', ('projets', 'technique', 'dev1')),
                ('Budget marketing', ('marketing', 'finance', 'direction')),
                ('Accueil des stagiaires', ('rh', 'design')),
            )
        ):
            talk = Conversation.objects.create(subject=f'{MARKER} {subject}', created_by=self.users[people[0]])
            talk.participants.set([self.users[p] for p in people])
            Message.objects.bulk_create(
                [
                    Message(conversation=talk, sender=self.users[p], body=text)
                    for p, text in zip(people, ('Bonjour, on fait le point ?', 'Oui, demain à 10 h.', 'Noté, merci.'))
                ]
            )
            self.created[Conversation._meta.verbose_name_plural] += 1
        Notification.objects.bulk_create(
            [
                Notification(
                    user=u,
                    title=f'{MARKER} Bienvenue',
                    message='Notification de démonstration.',
                    notification_type='general',
                )
                for u in self.users.values()
            ]
        )
        ActivityLog.objects.bulk_create(
            [
                ActivityLog(
                    user=u, action='Démonstration', description=f'{MARKER} Activité fictive de {u.get_full_name()}.'
                )
                for u in self.users.values()
            ]
        )
        for n in range(4):
            TeamReportHistory.objects.create(
                report_type='weekly',
                title=f'{MARKER} Rapport hebdomadaire {n + 1}',
                period_start=self.at(-7 * (n + 1)),
                period_end=self.at(-7 * n),
                recipient_count=11,
                sent_count=11,
                sent_at=self.at(-7 * n),
            )

    def books(self):
        """Post the documents that were written quietly, then prove the ledger agrees."""
        for prefix in ('DEMO-FACT-', 'DEMO-PAY-'):
            self.docs += (
                Invoice.objects.filter(invoice_number__startswith=prefix)
                if 'FACT' in prefix
                else Payment.objects.filter(reference__startswith=prefix)
            )
        self.docs += Expense.objects.filter(description__startswith=MARKER)
        for model, pk in dict.fromkeys((type(d), d.pk) for d in self.docs):
            ledger.sync(model, pk, self.cfo)
