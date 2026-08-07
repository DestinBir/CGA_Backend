from django.db import models

MODULES = [
    ('dashboard', 'Tableau de bord'),
    ('customers', 'Clients'),
    ('quotations', 'Devis'),
    ('proformas', 'Proformas'),
    ('orders', 'Commandes'),
    ('production', 'Production'),
    ('inventory', 'Stocks'),
    ('invoices', 'Facturation'),
    ('payments', 'Paiements'),
    ('deliveries', 'Livraisons'),
    ('reports', 'Rapports'),
    ('settings', 'Paramètres'),
]

ACTIONS = [
    ('view', 'View'),
    ('create', 'Create'),
    ('update', 'Update'),
    ('delete', 'Delete'),
    ('export', 'Export'),
    ('approve', 'Approve'),
]


class Permission(models.Model):
    code = models.CharField('Code', max_length=50, unique=True)
    name = models.CharField('Nom', max_length=100)
    module = models.CharField('Module', max_length=30, choices=MODULES)
    action = models.CharField('Action', max_length=20, choices=ACTIONS)

    class Meta:
        ordering = ['module', 'action']

    def __str__(self):
        return self.name

    @classmethod
    def ensure(cls):
        for module_code, module_name in MODULES:
            for action_code, action_name in ACTIONS:
                cls.objects.get_or_create(
                    code=f'{module_code}.{action_code}',
                    defaults={'name': f'{module_name} — {action_name}', 'module': module_code, 'action': action_code},
                )


class Role(models.Model):
    code = models.CharField('Code', max_length=30, unique=True)
    name = models.CharField('Nom', max_length=100)
    description = models.TextField('Description', blank=True)
    permissions = models.ManyToManyField(Permission, blank=True, related_name='roles')
    is_system = models.BooleanField(default=False)

    class Meta:
        ordering = ['name']

    def __str__(self):
        return self.name


class AuditLog(models.Model):
    ACTION_CHOICES = [
        ('create', 'Création'),
        ('update', 'Modification'),
        ('delete', 'Suppression'),
        ('view', 'Consultation'),
        ('login', 'Connexion'),
        ('logout', 'Déconnexion'),
        ('action', 'Action'),
        ('export', 'Export'),
    ]

    user = models.ForeignKey(
        'authentication.User', null=True, blank=True, on_delete=models.SET_NULL, related_name='audit_logs'
    )
    action = models.CharField('Action', max_length=20, choices=ACTION_CHOICES, default='action')
    app_label = models.CharField(max_length=100, blank=True)
    model_name = models.CharField(max_length=100, blank=True)
    object_id = models.CharField(max_length=50, blank=True)
    message = models.CharField(max_length=255, blank=True)
    ip = models.GenericIPAddressField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f'{self.user or "anon"} {self.action} {self.model_name}'


def audit(request, action, message='', app_label='', model_name='', object_id=''):
    user = getattr(request, 'user', None)
    AuditLog.objects.create(
        user=user if user and user.is_authenticated else None,
        action=action,
        message=message,
        app_label=app_label,
        model_name=model_name,
        object_id=str(object_id) if object_id else '',
        ip=request.META.get('REMOTE_ADDR') if request else None,
    )
