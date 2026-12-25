"""Permission catalog: derived from registered resources plus the gates below.

``sync()`` is idempotent and additive. Defaults are granted to a system role
only when a permission is first created, so administrators' edits survive.
"""
from fnmatch import fnmatchcase

from .models import Action, Permission, Role, RolePermission

VERB_LABELS = dict(Action.choices)

# codename: (label, sensitive). Gates used by the pre-existing dashboard views.
GATES = {
    'finance.manage_finance': ('Gérer les factures, proformas, paiements et dépenses', True),
    'crm.manage_crm': ('Gérer les clients, contacts, devis et candidatures', False),
    'projects.manage_projects': ('Gérer les projets', False),
    'services.manage_services': ('Gérer les services', False),
    'startups.manage_startups': ('Gérer les startups', False),
    'content.manage_content': ('Gérer le contenu du site public', False),
    'content.manage_ai': ("Utiliser les outils d'assistance", False),
    'internships.manage_internships': ('Gérer les stages et stagiaires', False),
    'recruitment.manage_recruitment': ("Gérer les offres d'emploi", False),
    'settings.manage_settings': ('Gérer les paramètres du site', True),
    'access.manage_users': ('Gérer les utilisateurs', True),
    'access.delete_users': ('Supprimer des utilisateurs', True),
    'access.view_security': ('Consulter la surveillance de sécurité', True),
    'access.view_role': ('Consulter les rôles et permissions', False),
    'access.manage_role': ('Créer et modifier les rôles', True),
    'access.assign_role': ('Attribuer des rôles', True),
    'access.manage_permission': ('Gérer les permissions individuelles', True),
    'access.manage_session': ("Révoquer les sessions d'autres utilisateurs", True),
    'access.view_audit': ("Consulter le journal d'audit", True),
    'access.export_audit': ("Exporter le journal d'audit", True),
    'dashboard.view_executive': ('Consulter le tableau de bord de direction', False),
}

# What any member of staff does for themselves; rows stay limited to their own.
SELF_SERVICE = [
    'organization.view_*', 'hr.view_leave_request', 'hr.create_leave_request', 'documents.view_document', 'documents.create_document',
    'projects.view_task', 'projects.update_task', 'projects.view_time_entry', 'projects.create_time_entry',
    'training.view_program', 'training.view_course',
]

LEGACY = {
    'admin': ['*'],
    'direction': [
        '*', '!access.view_security', '!access.delete_users', '!access.manage_role', '!access.manage_permission',
        '!api_management.*', '!access.assign_role', '!access.manage_session',
    ],
    'finance': [
        *SELF_SERVICE,
        'finance.*', 'accounting.*', 'subscriptions.*', 'crm.manage_crm', 'content.manage_ai', 'crm.view_*',
        'hr.view_employee', 'hr.view_salary', 'reporting.view_finance', 'reporting.view_subscriptions',
        'reporting.export_finance', 'reporting.export_subscriptions', 'products.view_*', 'dashboard.view_executive',
    ],
    'project_manager': [
        *SELF_SERVICE, 'reporting.export_projects', 'reporting.export_products', 'reporting.export_internships', 'reporting.export_training',
        'projects.*', 'startups.*', 'crm.manage_crm', 'services.manage_services', 'content.manage_ai',
        'internships.*', 'training.*', 'products.*', 'crm.view_*', 'organization.view_*', 'reporting.view_projects',
        'recruitment.manage_recruitment', 'reporting.view_internships', 'reporting.view_training', 'reporting.view_products',
        '!projects.view_all_projects',
    ],
    'marketing': [
        *SELF_SERVICE, 'reporting.view_communications', 'reporting.export_communications', 'reporting.export_crm',
        'crm.*', 'content.manage_content', 'services.manage_services', 'communications.*', 'internships.*',
        'recruitment.*', 'products.view_*', 'reporting.view_crm', 'reporting.view_recruitment',
        '!recruitment.approve_*',
    ],
    'employee': SELF_SERVICE,
    'internship': [],
    # Roles without a legacy equivalent, assignable as additional roles.
    'hr_manager': [*SELF_SERVICE, 'hr.*', 'recruitment.*', 'organization.*', 'documents.view_*', 'documents.create_*',
                   'reporting.view_hr', 'reporting.export_hr', 'reporting.view_recruitment',
                   'reporting.export_recruitment', 'training.view_*'],
    'accountant': ['accounting.*', 'finance.manage_finance', 'reporting.view_finance', 'reporting.export_finance',
                   '!accounting.approve_*'],
    'recruiter': ['recruitment.*', '!recruitment.approve_*', 'reporting.view_recruitment'],
    'auditor': ['*.view_*', '*.export_*', '!access.view_security', '!api_management.*'],
}
ROLE_NAMES = {
    'admin': 'Administrateur', 'direction': 'Direction', 'finance': 'Finance', 'marketing': 'Marketing',
    'project_manager': 'Responsable projet', 'employee': 'Employé', 'internship': 'Stagiaire',
    'hr_manager': 'Responsable RH', 'accountant': 'Comptable', 'recruiter': 'Recruteur', 'auditor': 'Auditeur',
}


def matches(patterns, codename):
    allowed = any(fnmatchcase(codename, p) for p in patterns if not p.startswith('!'))
    return allowed and not any(fnmatchcase(codename, p[1:]) for p in patterns if p.startswith('!'))


def catalog():
    """{codename: (label, module, action, sensitive)}"""
    from apps.erp.resource import registry
    from apps.reporting.definitions import DOMAINS

    entries = {}
    for code, (label, sensitive) in GATES.items():
        module, rest = code.split('.')
        verb = rest.split('_')[0]
        entries[code] = (label, module, verb if verb in VERB_LABELS else 'manage', sensitive)
    for slug, label in DOMAINS.items():
        entries.setdefault(f'reporting.view_{slug}', (f'Consulter les rapports : {label}', 'reporting', 'view', False))
        entries.setdefault(f'reporting.export_{slug}', (f'Exporter les rapports : {label}', 'reporting', 'export', False))
    for resource in registry.values():
        for verb in resource.verbs():
            entries.setdefault(resource.code(verb), (
                f'{VERB_LABELS.get(verb, "Gérer")} : {resource.label_plural}', resource.module,
                verb if verb in VERB_LABELS else 'manage',
                resource.sensitive_module or verb in ('approve', 'reject'),
            ))
        for code in resource.sensitive.values():
            module, rest = code.split('.')
            verb = rest.split('_')[0]
            entries.setdefault(code, (f'Données sensibles : {rest.replace("_", " ")}', module,
                                      verb if verb in VERB_LABELS else 'view', True))
        for code, label, sensitive in getattr(resource, 'extra_permissions', ()):
            verb = code.split('.')[1].split('_')[0]
            entries.setdefault(code, (label, resource.module, verb if verb in VERB_LABELS else 'manage', sensitive))
    return entries


def sync():
    entries = catalog()
    existing = set(Permission.objects.values_list('codename', flat=True))
    Permission.objects.bulk_create([
        Permission(codename=code, name=label[:200], module=module, action=action, is_sensitive=sensitive,
                   is_system=True)
        for code, (label, module, action, sensitive) in entries.items() if code not in existing
    ])
    new = {p.codename: p for p in Permission.objects.filter(codename__in=set(entries) - existing)}
    grants = []
    for slug, patterns in LEGACY.items():
        role, created = Role.objects.get_or_create(slug=slug, defaults={'name': ROLE_NAMES[slug], 'is_system': True})
        pool = {p.codename: p for p in Permission.objects.filter(is_system=True)} if created else new
        grants += [RolePermission(role=role, permission=p) for code, p in pool.items() if matches(patterns, code)]
    RolePermission.objects.bulk_create(grants, ignore_conflicts=True)
    from .services import invalidate
    invalidate()
    return len(new), len(grants)


def sync_after_migrate(sender, using='default', plan=None, apps=None, **kwargs):
    from django.db import connections
    if using != 'default' or Permission._meta.db_table not in connections[using].introspection.table_names():
        return
    sync()
