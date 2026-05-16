# Code Review - CGA Backend

**Date:** May 16, 2026  
**Project:** CGA_Backend (Django 5.0)  
**Reviewer:** Code Analysis

---

## 🔴 CRITICAL ISSUES

### 1. **Hardcoded Credentials in Settings** 
**File:** [main/settings.py](main/settings.py#L135-L147)  
**Severity:** CRITICAL

```python
EMAIL_HOST_USER = 'newsletter@codegrowthalive.com'
EMAIL_HOST_PASSWORD = 'codegrowthalive@2026'
```

**Issues:**
- Credentials exposed in version control
- Email password visible in code
- Violates 12-factor app principles

**Fix:**
```python
from os import getenv
from dotenv import load_dotenv

load_dotenv()
EMAIL_HOST_USER = getenv('EMAIL_HOST_USER')
EMAIL_HOST_PASSWORD = getenv('EMAIL_HOST_PASSWORD')
```

**Action:** Create `.env` file and add to `.gitignore`

---

### 2. **DEBUG=True in Production**
**File:** [main/settings.py](main/settings.py#L9)  
**Severity:** CRITICAL

```python
DEBUG = True  # SECURITY WARNING comment ignored
ALLOWED_HOSTS = ["*"]
```

**Issues:**
- Exposes sensitive information in error pages
- Allows template debugging
- Wild ALLOWED_HOSTS creates vulnerability

**Fix:**
```python
DEBUG = getenv('DEBUG', 'False') == 'True'
ALLOWED_HOSTS = getenv('ALLOWED_HOSTS', 'localhost').split(',')
```

---

### 3. **SECRET_KEY Exposed**
**File:** [main/settings.py](main/settings.py#L6)  
**Severity:** CRITICAL

```python
SECRET_KEY = 'R-YefRuTG7foasBQOPrC93WAdFXTk5ZayrD5U2_-seo64NgxJIbvY2QKh-C4EJr3uzfla_9bs0FEByz259Dp9ME1xbzfhQ'
```

**Fix:** Move to environment variable immediately after code review

---

### 4. **Plaintext Email Password Fallback**
**File:** [main/settings.py](main/settings.py#L150-L152)  
**Severity:** HIGH

```python
EMAIL_BACKEND = (
    'django.core.mail.backends.smtp.EmailBackend'
    if EMAIL_HOST_PASSWORD else
    'django.core.mail.backends.console.EmailBackend'
)
```

**Issue:** Condition is too subtle; console backend might be used in production silently

**Fix:**
```python
if not EMAIL_HOST_PASSWORD:
    raise ImproperlyConfigured("EMAIL_HOST_PASSWORD must be set")
EMAIL_BACKEND = 'django.core.mail.backends.smtp.EmailBackend'
```

---

## 🟠 PERFORMANCE ISSUES

### 5. **Typo in Service Function**
**File:** [finance/views.py](finance/views.py#L44)  
**Severity:** MEDIUM

```python
'overdue': len(InvoiceService.get_ovverdue_invoices()),  # Typo: "ovverdue"
```

**Fix:** Rename to `get_overdue_invoices()`

---

### 6. **Expensive Property Calculations**
**File:** [clients/models.py](clients/models.py#L77-L84)  
**Severity:** MEDIUM

```python
@property
def total_revenue(self):
    return sum(project.budget for project in self.projects.all())

@property
def outstanding_balance(self):
    total_invoiced = sum(invoice.total_amount for invoice in self.invoices.all())
    total_paid = sum(payment.amount for payment in self.payments.all())
    return total_invoiced - total_paid
```

**Issues:**
- N+1 queries in list views
- Recalculated on every access
- No caching

**Fix:**
```python
def get_total_revenue(self):
    """Use in views; avoid in templates"""
    from django.db.models import Sum
    return (
        self.projects.aggregate(total=Sum('budget'))['total'] or Decimal('0')
    )

def get_outstanding_balance(self):
    from django.db.models import Sum, Case, When, DecimalField
    # More efficient calculation using aggregation
    invoices_total = (
        self.invoices.aggregate(total=Sum('total_amount'))['total'] or Decimal('0')
    )
    payments_total = (
        self.payments.aggregate(total=Sum('amount'))['total'] or Decimal('0')
    )
    return invoices_total - payments_total
```

---

### 7. **Missing Query Optimizations in Views**
**File:** [finance/views.py](finance/views.py#L34-L35)  
**Severity:** MEDIUM

```python
def get_queryset(self):
    queryset = Invoice.objects.all().select_related('client', 'project', 'created_by')
    # Good, but prefetch_related needed for line_items
```

**Fix:**
```python
from django.db.models import Prefetch

def get_queryset(self):
    return (
        Invoice.objects
        .select_related('client', 'project', 'created_by')
        .prefetch_related('line_items', 'payments')
        .order_by('-issue_date')
    )
```

---

## 🟡 CODE QUALITY ISSUES

### 8. **Missing Validation in save() Methods**
**File:** [finance/models.py](finance/models.py#L113-L121)  
**Severity:** MEDIUM

```python
def save(self, *args, **kwargs):
    if not self.debit_account_code:
        self.debit_account_code = PAYMENT_METHOD_ACCOUNT_CODES.get(
            self.payment_method,
            OHADA_ACCOUNTS["bank"][0],
        )
    super().save(*args, **kwargs)
```

**Issues:**
- No validation before save
- Silent fallback behavior
- Missing required field checks

**Fix:**
```python
from django.core.exceptions import ValidationError

def clean(self):
    super().clean()
    if not self.payment_method:
        raise ValidationError({'payment_method': 'Payment method is required'})
    if self.amount <= 0:
        raise ValidationError({'amount': 'Amount must be positive'})
    
def save(self, *args, **kwargs):
    self.full_clean()  # Validates before saving
    if not self.debit_account_code:
        self.debit_account_code = PAYMENT_METHOD_ACCOUNT_CODES.get(
            self.payment_method,
            OHADA_ACCOUNTS["bank"][0],
        )
    super().save(*args, **kwargs)
```

---

### 9. **Repeated Accounting Logic**
**File:** [finance/models.py](finance/models.py)  
**Severity:** MEDIUM

`Invoice`, `Payment`, and `Expense` models all have `@property accounting_entries` with similar patterns.

**Issue:** Code duplication, hard to maintain

**Fix:** Create a service class:

```python
# finance/accounting_service.py
class AccountingEntryService:
    @staticmethod
    def get_invoice_entries(invoice):
        return [...]
    
    @staticmethod
    def get_payment_entries(payment):
        return [...]
    
    @staticmethod
    def get_expense_entries(expense):
        return [...]
```

Then in models:
```python
@property
def accounting_entries(self):
    from .accounting_service import AccountingEntryService
    return AccountingEntryService.get_invoice_entries(self)
```

---

### 10. **Signal Handlers in save() Methods**
**File:** [finance/models.py](finance/models.py#L115-L120)  
**Severity:** MEDIUM

```python
def save(self, *args, **kwargs):
    is_new = self.pk is None
    super().save(*args, **kwargs)
    if is_new:
        emit_new_invoice_event(self)
```

**Issue:** Direct function calls in save() can cause:
- Circular dependencies
- Hard to test
- Hidden side effects

**Fix:** Use Django signals instead:

```python
# In signals.py
from django.db.models.signals import post_save
from django.dispatch import receiver

@receiver(post_save, sender=Invoice)
def emit_new_invoice_signal(sender, instance, created, **kwargs):
    if created:
        emit_new_invoice_event(instance)

# In apps.py
class FinanceConfig(AppConfig):
    def ready(self):
        import finance.signals
```

Then remove from model:
```python
def save(self, *args, **kwargs):
    if not self.invoice_number:
        self.invoice_number = generate_invoice_number()
    super().save(*args, **kwargs)
```

---

### 11. **Missing null/blank Consistency**
**File:** [accounts/models.py](accounts/models.py)  
**Severity:** LOW

```python
avatar = models.ImageField(upload_to='avatars/', blank=True, null=True)
# Inconsistent: should be blank=True, null=False for FileField/ImageField
```

**Fix:** FileField should use `blank=True` only:
```python
avatar = models.ImageField(upload_to='avatars/', blank=True)
```

---

### 12. **Missing Database Indexes**
**File:** [finance/models.py](finance/models.py)  
**Severity:** LOW

```python
class Invoice(HasStatusMixin):
    invoice_number = models.CharField(max_length=50, unique=True, blank=True, null=True)
    client = models.ForeignKey('clients.Client', ...)
```

**Fix:** Add indexes for common filters:
```python
class Meta:
    verbose_name = 'Facture'
    verbose_name_plural = 'Factures'
    ordering = ['-issue_date']
    indexes = [
        models.Index(fields=['client', '-issue_date']),
        models.Index(fields=['status', '-issue_date']),
        models.Index(fields=['-created_at']),
    ]
```

---

## 🟢 BEST PRACTICES

### 13. **Missing Logging Configuration**
**File:** [main/settings.py](main/settings.py#L155-L165)  
**Severity:** LOW

Current logging only logs to console at INFO level.

**Recommendation:**
```python
LOGGING = {
    'version': 1,
    'disable_existing_loggers': False,
    'formatters': {
        'verbose': {
            'format': '{levelname} {asctime} {module} {message}',
            'style': '{',
        },
    },
    'handlers': {
        'file': {
            'level': 'INFO',
            'class': 'logging.handlers.RotatingFileHandler',
            'filename': BASE_DIR / 'logs' / 'django.log',
            'maxBytes': 1024 * 1024 * 5,
            'backupCount': 5,
            'formatter': 'verbose',
        },
        'console': {
            'level': 'DEBUG',
            'class': 'logging.StreamHandler',
            'formatter': 'verbose',
        },
    },
    'root': {
        'handlers': ['file', 'console'],
        'level': 'INFO',
    },
    'loggers': {
        'django': {
            'handlers': ['file', 'console'],
            'level': 'INFO',
            'propagate': False,
        },
    },
}
```

---

### 14. **Missing Timezone-Aware Datetime Handling**
**File:** [clients/models.py](clients/models.py#L67-L68)  
**Severity:** LOW

```python
created_at = models.DateTimeField(auto_now_add=True)
updated_at = models.DateTimeField(auto_now=True)
```

**Recommendation:** Add `auto_now` fields are already timezone-aware when `USE_TZ=True`. ✓ Good!

---

### 15. **Missing Docstrings**
**File:** Multiple files  
**Severity:** LOW

Classes and methods lack comprehensive docstrings.

**Recommendation:**
```python
def get_outstanding_balance(self) -> Decimal:
    """
    Calculate total outstanding balance for this client.
    
    Returns the difference between total invoiced amount and total paid amount.
    
    Returns:
        Decimal: Outstanding balance (negative if overpaid)
        
    Example:
        >>> client.get_outstanding_balance()
        Decimal('5000.00')
    """
```

---

### 16. **Missing Type Hints**
**File:** Multiple files  
**Severity:** LOW

No type hints in Python code.

**Recommendation:**
```python
from typing import Optional, List, Dict
from decimal import Decimal

def get_accounting_entries(self) -> List[Dict[str, Any]]:
    """Return list of accounting entries"""
    pass

def outstanding_balance(self) -> Decimal:
    """Calculate outstanding balance"""
    pass
```

---

### 17. **Missing Environment Configuration**
**File:** [main/settings.py](main/settings.py)  
**Severity:** MEDIUM

No `.env` file support or environment variable usage.

**Recommendation:** Install python-decouple or python-dotenv
```bash
pip install python-decouple
```

Then update settings:
```python
from decouple import config

DEBUG = config('DEBUG', default=False, cast=bool)
SECRET_KEY = config('SECRET_KEY')
ALLOWED_HOSTS = config('ALLOWED_HOSTS', cast=Csv)
EMAIL_HOST = config('EMAIL_HOST')
EMAIL_HOST_USER = config('EMAIL_HOST_USER')
EMAIL_HOST_PASSWORD = config('EMAIL_HOST_PASSWORD')
```

---

### 18. **Missing Error Handling in Services**
**File:** [finance/services.py](finance/services.py)  
**Severity:** MEDIUM

No try-catch blocks or error handling visible in service methods.

**Recommendation:**
```python
from django.core.exceptions import ValidationError
import logging

logger = logging.getLogger(__name__)

class InvoiceService:
    @staticmethod
    def get_overdue_invoices():
        try:
            # Calculate overdue invoices
            return Invoice.objects.filter(...)
        except Exception as e:
            logger.error(f"Error calculating overdue invoices: {e}")
            raise
```

---

## 📋 SUMMARY

| Category | Critical | High | Medium | Low |
|----------|----------|------|--------|-----|
| Security | 3 | 1 | 1 | 0 |
| Performance | 0 | 0 | 4 | 0 |
| Quality | 0 | 0 | 6 | 8 |
| **Total** | **3** | **1** | **11** | **8** |

---

## 🎯 PRIORITY FIXES (In Order)

1. **Immediate (Today):**
   - Move credentials to `.env` file
   - Fix `DEBUG=True`
   - Move `SECRET_KEY` to environment

2. **This Week:**
   - Fix typo: `get_ovverdue_invoices()`
   - Add validation in save() methods
   - Implement signals instead of direct calls
   - Add query optimizations

3. **This Sprint:**
   - Refactor repeated accounting logic
   - Add type hints
   - Add comprehensive logging
   - Add database indexes
   - Add docstrings

---

## 📚 Resources

- Django Security: https://docs.djangoproject.com/en/5.0/topics/security/
- 12-Factor App: https://12factor.net/
- Django ORM Performance: https://docs.djangoproject.com/en/5.0/topics/db/optimization/
- Python Type Hints: https://docs.python.org/3/library/typing.html

---

**Next Steps:** Create issues for each finding and assign to team members.
