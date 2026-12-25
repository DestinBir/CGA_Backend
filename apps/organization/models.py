from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.utils import timezone

from apps.access.models import AppendOnlyModel

USER = settings.AUTH_USER_MODEL


class Stamped(models.Model):
    created_at = models.DateTimeField('Créé le', auto_now_add=True)
    updated_at = models.DateTimeField('Mis à jour le', auto_now=True)
    created_by = models.ForeignKey(USER, on_delete=models.SET_NULL, null=True, blank=True, editable=False,
                                   related_name='%(app_label)s_%(class)s_created')

    class Meta:
        abstract = True


class CompanyProfile(Stamped):
    legal_name = models.CharField('Raison sociale', max_length=200)
    trade_name = models.CharField('Nom commercial', max_length=200, blank=True)
    legal_form = models.CharField('Forme juridique', max_length=100, blank=True)
    registration_number = models.CharField('RCCM', max_length=100, blank=True)
    tax_number = models.CharField('Numéro fiscal', max_length=100, blank=True)
    national_id = models.CharField('Identification nationale', max_length=100, blank=True)
    founded_on = models.DateField('Date de création', null=True, blank=True)
    email = models.EmailField('E-mail', blank=True)
    phone = models.CharField('Téléphone', max_length=100, blank=True)
    website = models.URLField('Site web', blank=True)
    address = models.TextField('Siège social', blank=True)
    base_currency = models.CharField('Devise de référence', max_length=3, default='USD',
                                     choices=[('USD', 'USD'), ('CDF', 'CDF')])

    class Meta:
        verbose_name = "Profil de l'entreprise"
        verbose_name_plural = "Profil de l'entreprise"

    def __str__(self):
        return self.trade_name or self.legal_name

    def clean(self):
        if not self.pk and CompanyProfile.objects.exists():
            raise ValidationError("Le profil de l'entreprise existe déjà : modifiez-le.")


class Branch(Stamped):
    name = models.CharField('Nom', max_length=150, unique=True)
    code = models.CharField('Code', max_length=20, unique=True)
    city = models.CharField('Ville', max_length=100)
    country = models.CharField('Pays', max_length=100, default='RDC')
    address = models.TextField('Adresse', blank=True)
    phone = models.CharField('Téléphone', max_length=50, blank=True)
    is_headquarters = models.BooleanField('Siège', default=False)
    is_active = models.BooleanField('Actif', default=True)

    class Meta:
        ordering = ['-is_headquarters', 'name']
        verbose_name = 'Site'
        verbose_name_plural = 'Sites et agences'

    def __str__(self):
        return self.name


class DepartmentDetail(Stamped):
    """Hierarchy for the department shared with internships (no duplicate department table)."""

    department = models.OneToOneField('internships.Department', on_delete=models.CASCADE, related_name='detail',
                                      verbose_name='Département')
    parent = models.ForeignKey('internships.Department', on_delete=models.PROTECT, null=True, blank=True,
                               related_name='child_details', verbose_name='Département parent')
    head = models.ForeignKey(USER, on_delete=models.SET_NULL, null=True, blank=True, related_name='headed_departments',
                             verbose_name='Responsable')
    branch = models.ForeignKey(Branch, on_delete=models.SET_NULL, null=True, blank=True, related_name='departments',
                               verbose_name='Site')
    cost_center = models.CharField('Centre de coût', max_length=30, blank=True)

    class Meta:
        ordering = ['department__name']
        verbose_name = 'Rattachement de département'
        verbose_name_plural = 'Hiérarchie des départements'

    def __str__(self):
        return str(self.department)

    def clean(self):
        seen, current = {self.department_id}, self.parent_id
        while current:
            if current in seen:
                raise ValidationError({'parent': 'Cette hiérarchie formerait une boucle.'})
            seen.add(current)
            current = DepartmentDetail.objects.filter(department_id=current).values_list('parent_id', flat=True).first()


class JobPosition(Stamped):
    title = models.CharField('Intitulé', max_length=200)
    department = models.ForeignKey('internships.Department', on_delete=models.PROTECT, related_name='positions',
                                   verbose_name='Département')
    grade = models.CharField('Grade', max_length=50, blank=True)
    description = models.TextField('Description', blank=True)
    headcount = models.PositiveIntegerField('Effectif prévu', default=1)
    is_active = models.BooleanField('Actif', default=True)

    class Meta:
        ordering = ['title']
        verbose_name = 'Poste'
        verbose_name_plural = 'Postes'
        constraints = [models.UniqueConstraint(fields=['title', 'department'], name='org_unique_position')]

    def __str__(self):
        return self.title


class Team(Stamped):
    name = models.CharField('Nom', max_length=150, unique=True)
    department = models.ForeignKey('internships.Department', on_delete=models.SET_NULL, null=True, blank=True,
                                   related_name='teams', verbose_name='Département')
    lead = models.ForeignKey(USER, on_delete=models.SET_NULL, null=True, blank=True, related_name='led_teams',
                             verbose_name='Responsable')
    members = models.ManyToManyField(USER, blank=True, related_name='teams', verbose_name='Membres')
    purpose = models.TextField('Mission', blank=True)
    is_active = models.BooleanField('Active', default=True)

    class Meta:
        ordering = ['name']
        verbose_name = 'Équipe'
        verbose_name_plural = 'Équipes'

    def __str__(self):
        return self.name


class OrganizationChange(AppendOnlyModel):
    kind = models.CharField('Type', max_length=40)
    summary = models.CharField('Changement', max_length=300)
    before = models.JSONField('Avant', default=dict, blank=True)
    after = models.JSONField('Après', default=dict, blank=True)
    changed_by = models.ForeignKey(USER, on_delete=models.SET_NULL, null=True, related_name='+',
                                   verbose_name='Par')
    created_at = models.DateTimeField('Date', auto_now_add=True)

    class Meta:
        ordering = ['-created_at', '-pk']
        verbose_name = "Changement d'organisation"
        verbose_name_plural = "Historique de l'organisation"

    def __str__(self):
        return self.summary


class Announcement(Stamped):
    STATUS = [('draft', 'Brouillon'), ('published', 'Publiée'), ('archived', 'Archivée')]
    title = models.CharField('Titre', max_length=200)
    body = models.TextField('Message')
    department = models.ForeignKey('internships.Department', on_delete=models.CASCADE, null=True, blank=True,
                                   related_name='announcements', verbose_name='Destinataires',
                                   help_text="Laissez vide pour toute l'entreprise.")
    status = models.CharField('Statut', max_length=20, choices=STATUS, default='draft', editable=False)
    is_pinned = models.BooleanField('Épinglée', default=False)
    published_at = models.DateTimeField('Publiée le', null=True, blank=True, editable=False)
    expires_at = models.DateTimeField('Expire le', null=True, blank=True)

    class Meta:
        ordering = ['-is_pinned', '-published_at', '-created_at']
        verbose_name = 'Annonce interne'
        verbose_name_plural = 'Annonces internes'

    def __str__(self):
        return self.title

    @classmethod
    def current_for(cls, user):
        now = timezone.now()
        employee = getattr(user, 'employee', None)
        audience = models.Q(department__isnull=True)
        if employee is not None:
            audience |= models.Q(department=employee.department_id)
        return cls.objects.filter(audience, status='published').filter(
            models.Q(expires_at__isnull=True) | models.Q(expires_at__gt=now))
