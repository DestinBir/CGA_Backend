"""
Central status enums for projects, invoices, and financial validation.
Defines allowed values and transitions for all status fields across apps.
"""

from django.db import models


class ProjectStatus(models.TextChoices):
    """Project lifecycle statuses"""
    DRAFT = 'draft', 'Brouillon'
    REVIEW = 'review', 'En revue'
    ACTIVE = 'active', 'Actif'
    ON_HOLD = 'on_hold', 'En pause'
    COMPLETED = 'completed', 'Terminé'
    ARCHIVED = 'archived', 'Archivé'
    CANCELLED = 'cancelled', 'Annulé'


class InvoiceStatus(models.TextChoices):
    """Invoice lifecycle statuses"""
    DRAFT = 'draft', 'Brouillon'
    SENT = 'sent', 'Envoyée'
    PARTIALLY_PAID = 'partially_paid', 'Partiellement payée'
    PAID = 'paid', 'Payée'
    OVERDUE = 'overdue', 'En retard'
    CANCELLED = 'cancelled', 'Annulé'


class FinancialValidationStatus(models.TextChoices):
    """Financial entry validation statuses"""
    PENDING = 'pending', 'En attente'
    APPROVED = 'approved', 'Approuvé'
    REJECTED = 'rejected', 'Rejeté'


# Status transitions - separate from enums to avoid enum definition issues
PROJECT_TRANSITIONS = {
    ProjectStatus.DRAFT: [ProjectStatus.REVIEW, ProjectStatus.CANCELLED],
    ProjectStatus.REVIEW: [ProjectStatus.ACTIVE, ProjectStatus.DRAFT, ProjectStatus.CANCELLED],
    ProjectStatus.ACTIVE: [ProjectStatus.ON_HOLD, ProjectStatus.COMPLETED, ProjectStatus.CANCELLED],
    ProjectStatus.ON_HOLD: [ProjectStatus.ACTIVE, ProjectStatus.CANCELLED],
    ProjectStatus.COMPLETED: [ProjectStatus.ARCHIVED],
    ProjectStatus.ARCHIVED: [],
    ProjectStatus.CANCELLED: [ProjectStatus.ARCHIVED],
}

INVOICE_TRANSITIONS = {
    InvoiceStatus.DRAFT: [InvoiceStatus.SENT, InvoiceStatus.CANCELLED],
    InvoiceStatus.SENT: [InvoiceStatus.PARTIALLY_PAID, InvoiceStatus.PAID, InvoiceStatus.OVERDUE, InvoiceStatus.CANCELLED],
    InvoiceStatus.PARTIALLY_PAID: [InvoiceStatus.PAID, InvoiceStatus.OVERDUE, InvoiceStatus.CANCELLED],
    InvoiceStatus.PAID: [InvoiceStatus.CANCELLED],
    InvoiceStatus.OVERDUE: [InvoiceStatus.PAID, InvoiceStatus.CANCELLED],
    InvoiceStatus.CANCELLED: [],
}

FINANCIAL_TRANSITIONS = {
    FinancialValidationStatus.PENDING: [FinancialValidationStatus.APPROVED, FinancialValidationStatus.REJECTED],
    FinancialValidationStatus.APPROVED: [],
    FinancialValidationStatus.REJECTED: [FinancialValidationStatus.PENDING],
}

# Map of all status enums for easy lookup
STATUS_ENUMS = {
    'project': ProjectStatus,
    'invoice': InvoiceStatus,
    'financial': FinancialValidationStatus,
}

# Map of all transitions
TRANSITIONS_MAP = {
    ProjectStatus: PROJECT_TRANSITIONS,
    InvoiceStatus: INVOICE_TRANSITIONS,
    FinancialValidationStatus: FINANCIAL_TRANSITIONS,
}


def get_allowed_transitions(status_enum_class, current_status):
    """
    Get allowed next statuses for a given current status.
    
    Args:
        status_enum_class: ProjectStatus, InvoiceStatus, or FinancialValidationStatus
        current_status: Current status value
        
    Returns:
        List of allowed next status values
    """
    transitions = TRANSITIONS_MAP.get(status_enum_class, {})
    return transitions.get(current_status, [])
