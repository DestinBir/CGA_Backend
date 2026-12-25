from datetime import date, timedelta
from decimal import Decimal

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import FileExtensionValidator, MaxValueValidator, MinValueValidator
from django.db import models
from django.db.models import F, Q
from django.utils import timezone

from apps.access.models import AppendOnlyModel
from apps.organization.models import Stamped
from apps.core.utils.validators import validate_document_size

USER = settings.AUTH_USER_MODEL
CURRENCIES = [('USD', 'USD'), ('CDF', 'CDF')]
MONEY = dict(max_digits=14, decimal_places=2, validators=[MinValueValidator(Decimal('0'))])
DOCUMENTS = [FileExtensionValidator(['pdf', 'doc', 'docx', 'jpg', 'jpeg', 'png']), validate_document_size]


class Employee(Stamped):
    STATUS = [('active', 'Actif'), ('on_leave', 'En congé'), ('suspended', 'Suspendu'), ('terminated', 'Sorti')]
    GENDER = [('f', 'Femme'), ('m', 'Homme'), ('x', 'Autre / non précisé')]

    user = models.OneToOneField(USER, on_delete=models.SET_NULL, null=True, blank=True, related_name='employee',
                                verbose_name='Compte utilisateur')
    employee_number = models.CharField('Matricule', max_length=20, unique=True, blank=True, editable=False)
    first_name = models.CharField('Prénom', max_length=100)
    last_name = models.CharField('Nom', max_length=100)
    work_email = models.EmailField('E-mail professionnel', blank=True)
    work_phone = models.CharField('Téléphone professionnel', max_length=50, blank=True)
    department = models.ForeignKey('internships.Department', on_delete=models.PROTECT, related_name='employees',
                                   verbose_name='Département')
    position = models.ForeignKey('organization.JobPosition', on_delete=models.PROTECT, null=True, blank=True,
                                 related_name='employees', verbose_name='Poste')
    branch = models.ForeignKey('organization.Branch', on_delete=models.SET_NULL, null=True, blank=True,
                               related_name='employees', verbose_name='Site')
    manager = models.ForeignKey('self', on_delete=models.SET_NULL, null=True, blank=True, related_name='reports',
                                verbose_name='Supérieur hiérarchique')
    hired_on = models.DateField("Date d'embauche")
    left_on = models.DateField('Date de sortie', null=True, blank=True, editable=False)
    status = models.CharField('Statut', max_length=20, choices=STATUS, default='active', editable=False)
    # personal data — requires hr.view_personal_data
    birth_date = models.DateField('Date de naissance', null=True, blank=True)
    gender = models.CharField('Genre', max_length=1, choices=GENDER, blank=True)
    national_id = models.CharField("Numéro de pièce d'identité", max_length=100, blank=True)
    personal_email = models.EmailField('E-mail personnel', blank=True)
    personal_phone = models.CharField('Téléphone personnel', max_length=50, blank=True)
    home_address = models.TextField('Adresse', blank=True)
    emergency_contact = models.CharField("Contact d'urgence", max_length=200, blank=True)

    class Meta:
        ordering = ['last_name', 'first_name']
        verbose_name = 'Employé'
        verbose_name_plural = 'Employés'
        indexes = [models.Index(fields=['status', 'department'], name='hr_emp_status_dept_idx')]

    def __str__(self):
        return self.full_name

    @property
    def full_name(self):
        return f'{self.first_name} {self.last_name}'

    def clean(self):
        seen, current = {self.pk} if self.pk else set(), self.manager
        while current:
            if current.pk in seen:
                raise ValidationError({'manager': 'Cette hiérarchie formerait une boucle.'})
            seen.add(current.pk)
            current = current.manager

    def save(self, *args, **kwargs):
        creating = self._state.adding
        super().save(*args, **kwargs)
        if creating and not self.employee_number:
            self.employee_number = f'CGA-EMP-{self.pk:05d}'
            type(self).objects.filter(pk=self.pk).update(employee_number=self.employee_number)


class EmploymentHistory(AppendOnlyModel):
    employee = models.ForeignKey(Employee, on_delete=models.CASCADE, related_name='history', verbose_name='Employé')
    event = models.CharField('Événement', max_length=200)
    changes = models.JSONField('Changements', default=dict, blank=True)
    recorded_by = models.ForeignKey(USER, on_delete=models.SET_NULL, null=True, related_name='+', verbose_name='Par')
    created_at = models.DateTimeField('Date', auto_now_add=True)

    class Meta:
        ordering = ['-created_at', '-pk']
        verbose_name = 'Événement de carrière'
        verbose_name_plural = 'Historique de carrière'

    def __str__(self):
        return f'{self.employee} — {self.event}'


class EmploymentContract(Stamped):
    TYPES = [('cdi', 'CDI'), ('cdd', 'CDD'), ('consultant', 'Consultance'), ('internship', 'Stage')]
    STATUS = [('draft', 'Brouillon'), ('active', 'En vigueur'), ('ended', 'Échu'), ('terminated', 'Résilié')]

    employee = models.ForeignKey(Employee, on_delete=models.PROTECT, related_name='contracts', verbose_name='Employé')
    contract_type = models.CharField('Type', max_length=20, choices=TYPES, default='cdi')
    position = models.ForeignKey('organization.JobPosition', on_delete=models.PROTECT, null=True, blank=True,
                                 related_name='contracts', verbose_name='Poste')
    start_date = models.DateField('Début')
    end_date = models.DateField('Fin', null=True, blank=True)
    salary = models.DecimalField('Salaire mensuel', **MONEY)
    currency = models.CharField('Devise', max_length=3, choices=CURRENCIES, default='USD')
    weekly_hours = models.DecimalField('Heures par semaine', max_digits=4, decimal_places=1, default=40)
    terms = models.TextField('Clauses particulières', blank=True)
    document = models.FileField('Contrat signé', upload_to='hr/contracts/', blank=True, validators=DOCUMENTS)
    status = models.CharField('Statut', max_length=20, choices=STATUS, default='draft', editable=False)

    class Meta:
        ordering = ['-start_date']
        verbose_name = 'Contrat de travail'
        verbose_name_plural = 'Contrats de travail'
        constraints = [models.CheckConstraint(condition=Q(end_date__isnull=True) | Q(end_date__gte=F('start_date')),
                                              name='hr_contract_dates')]

    def __str__(self):
        return f'{self.get_contract_type_display()} — {self.employee}'

    def clean(self):
        if self.end_date and self.start_date and self.end_date < self.start_date:
            raise ValidationError({'end_date': 'La fin doit suivre le début.'})
        if self.contract_type in ('cdd', 'internship') and not self.end_date:
            raise ValidationError({'end_date': 'Une date de fin est requise pour ce type de contrat.'})


class EmployeeDocument(Stamped):
    KINDS = [('id', "Pièce d'identité"), ('diploma', 'Diplôme'), ('medical', 'Médical'), ('contract', 'Contrat'),
             ('other', 'Autre')]
    employee = models.ForeignKey(Employee, on_delete=models.CASCADE, related_name='documents', verbose_name='Employé')
    title = models.CharField('Titre', max_length=200)
    kind = models.CharField('Type', max_length=20, choices=KINDS, default='other')
    file = models.FileField('Fichier', upload_to='hr/documents/', validators=DOCUMENTS)
    expires_on = models.DateField('Expire le', null=True, blank=True)

    class Meta:
        ordering = ['-created_at']
        verbose_name = "Document d'employé"
        verbose_name_plural = "Documents d'employés"

    def __str__(self):
        return self.title


class Attendance(Stamped):
    STATUS = [('present', 'Présent'), ('late', 'En retard'), ('remote', 'À distance'), ('absent', 'Absent'),
              ('leave', 'En congé')]
    employee = models.ForeignKey(Employee, on_delete=models.CASCADE, related_name='attendances', verbose_name='Employé')
    date = models.DateField('Date', default=timezone.localdate)
    status = models.CharField('Statut', max_length=20, choices=STATUS, default='present')
    check_in = models.TimeField('Arrivée', null=True, blank=True)
    check_out = models.TimeField('Départ', null=True, blank=True)
    note = models.CharField('Note', max_length=255, blank=True)

    class Meta:
        ordering = ['-date', 'employee__last_name']
        verbose_name = 'Présence'
        verbose_name_plural = 'Présences'
        constraints = [models.UniqueConstraint(fields=['employee', 'date'], name='hr_unique_attendance',
                                               violation_error_message='Une présence existe déjà pour ce jour.')]

    def __str__(self):
        return f'{self.employee} — {self.date:%d/%m/%Y}'

    @property
    def hours(self):
        if not (self.check_in and self.check_out):
            return None
        minutes = (self.check_out.hour * 60 + self.check_out.minute) - (self.check_in.hour * 60 + self.check_in.minute)
        return round(minutes / 60, 2)

    def clean(self):
        if self.check_in and self.check_out and self.check_out <= self.check_in:
            raise ValidationError({'check_out': "Le départ doit suivre l'arrivée."})
        if self.date and self.date > timezone.localdate():
            raise ValidationError({'date': 'Une présence ne peut pas être future.'})


class LeaveType(Stamped):
    name = models.CharField('Nom', max_length=100, unique=True)
    annual_days = models.PositiveIntegerField('Jours par an', default=0, help_text='0 = sans plafond')
    is_paid = models.BooleanField('Payé', default=True)
    is_active = models.BooleanField('Actif', default=True)

    class Meta:
        ordering = ['name']
        verbose_name = 'Type de congé'
        verbose_name_plural = 'Types de congé'

    def __str__(self):
        return self.name


class LeaveRequest(Stamped):
    STATUS = [('pending', 'En attente'), ('approved', 'Approuvé'), ('rejected', 'Refusé'), ('cancelled', 'Annulé')]
    employee = models.ForeignKey(Employee, on_delete=models.CASCADE, related_name='leave_requests',
                                 verbose_name='Employé')
    leave_type = models.ForeignKey(LeaveType, on_delete=models.PROTECT, related_name='requests', verbose_name='Type')
    start_date = models.DateField('Du')
    end_date = models.DateField('Au')
    reason = models.TextField('Motif', blank=True)
    status = models.CharField('Statut', max_length=20, choices=STATUS, default='pending', editable=False)
    reviewed_by = models.ForeignKey(USER, on_delete=models.SET_NULL, null=True, blank=True, related_name='+',
                                    editable=False, verbose_name='Traité par')
    reviewed_at = models.DateTimeField('Traité le', null=True, blank=True, editable=False)
    review_note = models.CharField('Commentaire', max_length=255, blank=True, editable=False)

    class Meta:
        ordering = ['-start_date']
        verbose_name = 'Demande de congé'
        verbose_name_plural = 'Demandes de congé'
        constraints = [models.CheckConstraint(condition=Q(end_date__gte=F('start_date')), name='hr_leave_dates')]

    def __str__(self):
        return f'{self.leave_type} — {self.employee}'

    @property
    def days(self):
        """Working days (Monday to Friday), both ends included."""
        if not (self.start_date and self.end_date):
            return 0
        span = (self.end_date - self.start_date).days + 1
        return sum((self.start_date + timedelta(days=i)).weekday() < 5 for i in range(span))

    def clean(self):
        if not (self.start_date and self.end_date):
            return
        if self.end_date < self.start_date:
            raise ValidationError({'end_date': 'La fin doit suivre le début.'})
        if self.days == 0:
            raise ValidationError('La période ne contient aucun jour ouvrable.')
        if self.employee_id and LeaveRequest.objects.filter(
                employee_id=self.employee_id, status__in=['pending', 'approved'],
                start_date__lte=self.end_date, end_date__gte=self.start_date).exclude(pk=self.pk).exists():
            raise ValidationError('Cette période chevauche une autre demande.')


SCORE = dict(validators=[MinValueValidator(1), MaxValueValidator(5)], default=3)


class PerformanceReview(Stamped):
    STATUS = [('draft', 'Brouillon'), ('submitted', 'Transmise'), ('completed', 'Prise en compte')]
    employee = models.ForeignKey(Employee, on_delete=models.CASCADE, related_name='reviews', verbose_name='Employé')
    reviewer = models.ForeignKey(USER, on_delete=models.SET_NULL, null=True, blank=True, related_name='given_reviews',
                                 verbose_name='Évaluateur')
    period_start = models.DateField('Début de période')
    period_end = models.DateField('Fin de période')
    quality = models.PositiveSmallIntegerField('Qualité (1-5)', **SCORE)
    delivery = models.PositiveSmallIntegerField('Respect des délais (1-5)', **SCORE)
    teamwork = models.PositiveSmallIntegerField("Travail d'équipe (1-5)", **SCORE)
    initiative = models.PositiveSmallIntegerField('Initiative (1-5)', **SCORE)
    strengths = models.TextField('Points forts', blank=True)
    improvements = models.TextField("Axes d'amélioration", blank=True)
    goals = models.TextField('Objectifs', blank=True)
    employee_comment = models.TextField("Commentaire de l'employé", blank=True, editable=False)
    status = models.CharField('Statut', max_length=20, choices=STATUS, default='draft', editable=False)

    class Meta:
        ordering = ['-period_end']
        verbose_name = 'Évaluation de performance'
        verbose_name_plural = 'Évaluations de performance'

    def __str__(self):
        return f'{self.employee} — {self.period_end:%m/%Y}'

    @property
    def average(self):
        return round((self.quality + self.delivery + self.teamwork + self.initiative) / 4, 2)

    def clean(self):
        if self.period_start and self.period_end and self.period_end < self.period_start:
            raise ValidationError({'period_end': 'La fin doit suivre le début.'})


class SalaryRecord(Stamped):
    employee = models.ForeignKey(Employee, on_delete=models.PROTECT, related_name='salaries', verbose_name='Employé')
    amount = models.DecimalField('Salaire mensuel', **MONEY)
    currency = models.CharField('Devise', max_length=3, choices=CURRENCIES, default='USD')
    effective_from = models.DateField("Date d'effet")
    reason = models.CharField('Motif', max_length=255)

    class Meta:
        ordering = ['-effective_from', '-pk']
        verbose_name = 'Salaire'
        verbose_name_plural = 'Historique des salaires'
        constraints = [models.UniqueConstraint(fields=['employee', 'effective_from'], name='hr_unique_salary_date',
                                               violation_error_message='Un salaire existe déjà à cette date.')]

    def __str__(self):
        return f'{self.employee} — {self.effective_from:%d/%m/%Y}'

    @classmethod
    def current(cls, employee, on: date | None = None):
        return cls.objects.filter(employee=employee, effective_from__lte=on or timezone.localdate()).first()


class LifecycleTask(Stamped):
    KINDS = [('onboarding', 'Intégration'), ('offboarding', 'Départ')]
    STATUS = [('todo', 'À faire'), ('done', 'Fait')]
    employee = models.ForeignKey(Employee, on_delete=models.CASCADE, related_name='lifecycle_tasks',
                                 verbose_name='Employé')
    kind = models.CharField('Parcours', max_length=20, choices=KINDS)
    title = models.CharField('Tâche', max_length=200)
    assignee = models.ForeignKey(USER, on_delete=models.SET_NULL, null=True, blank=True, related_name='lifecycle_tasks',
                                 verbose_name='Responsable')
    due_date = models.DateField('Échéance', null=True, blank=True)
    status = models.CharField('Statut', max_length=10, choices=STATUS, default='todo', editable=False)
    completed_at = models.DateTimeField('Fait le', null=True, blank=True, editable=False)

    class Meta:
        ordering = ['status', 'due_date', 'pk']
        verbose_name = "Tâche d'intégration ou de départ"
        verbose_name_plural = 'Intégrations et départs'

    def __str__(self):
        return self.title
