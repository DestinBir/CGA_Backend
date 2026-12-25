"""
Auto-numbering utility for invoices and proformas
Generates unique, sequential numbers based on type and date
"""

from django.db import models
from django.utils import timezone
from datetime import datetime


def generate_invoice_number():
    """Generate unique invoice number: INV-YYYY-MM-XXXXX"""
    from apps.finance.models import Invoice
    
    today = timezone.now().date()
    year = today.year
    month = today.month
    
    # Count invoices created this month
    count = Invoice.objects.filter(
        issue_date__year=year,
        issue_date__month=month
    ).count() + 1
    
    invoice_number = f"INV-{year}-{month:02d}-{count:05d}"
    
    # Ensure uniqueness (in case of race conditions)
    while Invoice.objects.filter(invoice_number=invoice_number).exists():
        count += 1
        invoice_number = f"INV-{year}-{month:02d}-{count:05d}"
    
    return invoice_number


def generate_proforma_number():
    """Generate unique proforma number: PF-YYYY-MM-XXXXX"""
    from apps.finance.models import Proforma
    
    today = timezone.now().date()
    year = today.year
    month = today.month
    
    # Count proformas created this month
    count = Proforma.objects.filter(
        issue_date__year=year,
        issue_date__month=month
    ).count() + 1
    
    proforma_number = f"PF-{year}-{month:02d}-{count:05d}"
    
    # Ensure uniqueness (in case of race conditions)
    while Proforma.objects.filter(proforma_number=proforma_number).exists():
        count += 1
        proforma_number = f"PF-{year}-{month:02d}-{count:05d}"
    
    return proforma_number
