# CGA Backend Refactor - Complete Implementation Guide

## Overview

The CGA Backend has been successfully refactored to separate public website and internal dashboard with a centralized status management system.

## ✅ Completed Components

### 1. Core Infrastructure (`core/` app)

#### Status Management (`core/status/`)
- **enums.py**: Central status definitions
  - `ProjectStatus` (Draft, Review, Active, On Hold, Completed, Archived, Cancelled)
  - `InvoiceStatus` (Draft, Sent, Paid, Overdue, Cancelled)
  - `FinancialValidationStatus` (Pending, Approved, Rejected)
  - Static transition maps with allowed state changes

- **models.py**: 
  - `StatusLog` model for audit trail using GenericForeignKey
  - `HasStatusMixin` abstract model for status tracking on any model
  - `status_changed` signal emitted on all status transitions

- **services.py**:
  - `StatusTransitionService` with validation logic
  - Project-specific transition rules (milestones, archiving)
  - Invoice-specific transition rules (amount validation)
  - Context helpers for side effects

- **signals.py**:
  - Automatic signal handlers for status changes
  - Integration with project milestone completion
  - Event emission to notifications system

#### Notifications (`core/notifications/`)
- **email.py**:
  - `send_email_with_template()` - HTML email sender
  - `send_new_client_notification()` - triggered on client creation
  - `send_new_project_notification()` - triggered on project creation
  - `send_new_invoice_notification()` - triggered on invoice creation
  - `send_newsletter_confirmation()` - confirmation to subscriber
  - `notify_newsletter_system()` - notification to newsletter team
  - `send_contact_form_confirmation()` - confirmation to contact form submitter
  - `notify_contact_received()` - notification to admin

- **events.py**:
  - Custom signals: `status_change_event`, `new_client_event`, `new_project_event`, `new_invoice_event`
  - Event emitter functions linked to model operations

- **handlers.py**:
  - Signal receivers connecting events to email notifications
  - Dashboard notification creation (TODO for next phase)

#### Utilities (`core/utils/`)
- **models.py**:
  - `TimestampedModel` abstract base
  - `BaseModel` with is_active flag

### 2. Environment Configuration

- **Email settings** now live directly in `main/settings.py`
  - EMAIL_BACKEND, EMAIL_HOST, EMAIL_PORT
  - EMAIL_HOST_USER, EMAIL_HOST_PASSWORD, EMAIL_USE_SSL
  - DEFAULT_FROM_EMAIL
  - INFO_EMAIL, NEWSLETTER_EMAIL, DASHBOARD_URL

- **settings.py updated**:
  - Added `core` app to INSTALLED_APPS
  - Email configuration hardcoded with defaults
  - New settings for email recipients and dashboard URL
  - No environment variables required for basic setup

### 3. Model Refactoring

#### Projects (`projects/models.py`)
- Added `HasStatusMixin` inheritance
- Replaced old STATUS_CHOICES with centralized `ProjectStatus` enum
- Added `STATUS_ENUM` reference
- Added `save()` method to emit `new_project_event`
- Updated `is_overdue` property to use `ProjectStatus.COMPLETED`

#### Finance/Invoices (`finance/models.py`)
- Added `HasStatusMixin` inheritance
- Replaced old STATUS_CHOICES with centralized `InvoiceStatus` enum
- Added `STATUS_ENUM` reference
- Added `save()` method to emit `new_invoice_event`
- Updated `is_overdue` property to use `InvoiceStatus.PAID`

#### Clients (`clients/models.py`)
- Imported `emit_new_client_event`
- Added `save()` method to emit `new_client_event` on creation

### 4. Public Website Enhancement

#### Forms (`website/forms.py`)
- `ContactForm` - already existed, styled ready
- `NewsletterForm` - already existed
- `QuoteForm` - already existed

#### Views (`website/views.py`)
- **ContactView**:
  - Save contact message
  - Send `send_contact_form_confirmation()` to user
  - Send `notify_contact_received()` to admin
  
- **NewsletterSubscribeView**:
  - Save newsletter subscription
  - Send `send_newsletter_confirmation()` to subscriber
  - Send `notify_newsletter_system()` to newsletter team

#### Email Templates (`templates/emails/`)
- `new_client.html` - New client announcement
- `new_project.html` - New project announcement
- `new_invoice.html` - New invoice notification
- `newsletter_confirmation.html` - Bilingual newsletter subscription confirmation
- `newsletter_new_subscriber.html` - Admin notification of new subscription
- `contact_confirmation.html` - Confirmation sent to contact form submitter
- `contact_admin_notification.html` - Admin notification of new contact

### 5. Dashboard Infrastructure

#### Templates (`templates/dashboard/`)
- **base.html**:
  - Dark Tailwind CSS + Flowbite styling
  - Fixed sidebar navigation
  - Responsive layout
  - User menu placeholder
  - Breadcrumb support
  - Block structure for flexible content

- **dashboard.html** (Home):
  - Statistics cards (Clients, Projects, Invoices, Revenue)
  - Recent activity list
  - Notifications center
  - Dark theme with Tailwind colors

#### Views (`dashboard/views.py` updated)
- `DashboardHomeView` configured to use new `dashboard.html` template
- Context includes:
  - `total_clients` (active)
  - `active_projects` (status = active)
  - `pending_invoices` (status = sent)
  - `total_revenue` (sum of all invoices)

### 6. Migrations

Created migration files:
- `core/migrations/0001_initial.py` - StatusLog model creation
- `projects/migrations/0002_*` - Project status field updates
- `finance/migrations/0002_*` - Invoice status field updates

All migrations applied successfully to database.

## 📋 Architecture Overview

### Central Status Control
```
ProjectStatus/InvoiceStatus/FinancialValidationStatus
    ↓
HasStatusMixin (on Project, Invoice, Client)
    ↓
set_status() method with validation
    ↓
StatusLog audit entry + status_changed signal
    ↓
Signal handlers → Events → Email notifications
```

### Event Flow
```
Model.save() → emit_new_*_event()
    ↓
Signal receiver (handlers.py)
    ↓
Email function (email.py)
    ↓
Template rendered + sent via Django mail system
```

### Environment Configuration
```
settings.py (hardcoded for development)
    ↓
EMAIL_* and notification settings globally available
    ↓
core.notifications uses INSTALLED_APPS settings
    ↓
For production: edit settings.py or use server environment config
```

## 🚀 Usage Examples

### Setting Project Status
```python
project = Project.objects.get(pk=1)
project.set_status(
    ProjectStatus.ACTIVE,
    actor=request.user,
    reason="Project approved and started",
    metadata={'approved_by': 'manager.email@cga.com'}
)
```

### Accessing Transition History
```python
from core.status import StatusLog
from django.contrib.contenttypes.models import ContentType

project_ct = ContentType.objects.get_for_model(Project)
logs = StatusLog.objects.filter(
    content_type=project_ct,
    object_id=project.pk
).order_by('-created_at')
```

### Form Submission with Notifications
```python
# In views.py
contact = form.save()
send_contact_form_confirmation(contact)  # User gets confirmation
notify_contact_received(contact)  # Admin gets notification
```

## 🔧 Configuration Requirements

### 1. Email Configuration (main/settings.py)

**Development** (default - console backend):
```python
EMAIL_BACKEND = 'django.core.mail.backends.console.EmailBackend'
# Emails print to console - no SMTP needed
```

**Production** (SMTP):
 Edit `main/settings.py` to update:
```python
EMAIL_BACKEND = 'django.core.mail.backends.smtp.EmailBackend'
EMAIL_HOST = 'smtp.gmail.com'  # or your provider
EMAIL_PORT = 587
EMAIL_HOST_USER = 'your-email@gmail.com'
EMAIL_HOST_PASSWORD = 'your-mailbox-password'
EMAIL_USE_TLS = True
DEFAULT_FROM_EMAIL = 'noreply@codegrowthalive.com'
INFO_EMAIL = 'info@codegrowthalive.com'
NEWSLETTER_EMAIL = 'newsletter@codegroupthalive.com'
DASHBOARD_URL = 'https://dashboard.codegrowthalive.com/dashboard/'  # Used in emails
```

### 2. Gmail Setup (if using Gmail SMTP)
- Enable "Less secure app access" OR
- Use "App passwords" with 2FA enabled
- Generate 16-character app password and use as `EMAIL_HOST_PASSWORD`

### 3. Dynamic Dashboard URL
- `DASHBOARD_URL` in `settings.py` is a fallback for emails sent outside request context
- In templates, `DASHBOARD_URL` context variable is built dynamically via `context_processors.py`
- Example in email templates: `{{ DASHBOARD_URL }}projects/{{ project.id }}/`
Email backend already configured in settings.py:
```python
EMAIL_BACKEND = config('EMAIL_BACKEND', 
    default='django.core.mail.backends.console.EmailBackend')
```

For production (console backend for testing):
```
EMAIL_BACKEND=django.core.mail.backends.smtp.EmailBackend
EMAIL_HOST=smtp.gmail.com
EMAIL_PORT=587
EMAIL_USE_TLS=True
```

## 📧 Email Recipients

### Automatically Notified
- **INFO_EMAIL**: Receives notifications for new clients, projects, invoices, and contact form submissions
- **NEWSLETTER_EMAIL**: Receives new subscription notifications
- **User email** (from contact form): Receives confirmation of their message

## 🎯 Next Steps (Phase 2)

1. **Dashboard Modules**
   - Client CRUD with full templates
   - Project management with status workflows
   - Invoice management with PDF generation
   - Finance dashboard with charts

2. **Role-Based Access**
   - Define permission groups (Admin, Finance, ProjectManager, Sales)
   - Add permission checks to all dashboard views
   - Create middleware for role validation

3. **Advanced Features**
   - Dashboard notifications display
   - Activity logs UI
   - Status transition workflows
   - Financial dividends calculation
   - Automated invoice payment reminders

4. **Testing**
   - Unit tests for status transitions
   - Email integration tests
   - Template rendering tests
   - Permission tests

## 📁 Directory Structure

```
core/
├── __init__.py
├── apps.py (CoreConfig)
├── migrations/
│   └── 0001_initial.py (StatusLog)
├── notifications/
│   ├── __init__.py
│   ├── email.py (all notification functions)
│   ├── events.py (signals and emitters)
│   └── handlers.py (signal receivers)
├── status/
│   ├── __init__.py
│   ├── enums.py (ProjectStatus, InvoiceStatus, FinancialValidationStatus)
│   ├── models.py (StatusLog, HasStatusMixin)
│   ├── services.py (transition validation)
│   └── signals.py (status_changed handlers)
└── utils/
    ├── __init__.py
    └── models.py (TimestampedModel, BaseModel)

templates/
├── dashboard/
│   ├── base.html (dark Tailwind layout)
│   ├── dashboard.html (home with stats)
│   ├── clients/ (TODO: CRUD templates)
│   ├── projects/ (TODO: CRUD templates)
│   ├── finance/ (TODO: financial templates)
│   └── ...
├── emails/
│   ├── new_client.html
│   ├── new_project.html
│   ├── new_invoice.html
│   ├── newsletter_confirmation.html
│   ├── newsletter_new_subscriber.html
│   ├── contact_confirmation.html
│   └── contact_admin_notification.html
└── public_site/ (unchanged, existing site)
```

## 🔒 Security Notes

- Credentials in `main/settings.py`
- Email addresses in Django settings
- StatusLog tracks who changed what and when
- Dashboard behind LoginRequiredMixin
- Separating public and admin templates

## 🐛 Troubleshooting

### Email not sending
1. Check EMAIL_BACKEND in settings (default is console for development)
2. Verify EMAIL_HOST_USER and EMAIL_HOST_PASSWORD in `main/settings.py`
3. Check Django logs: Look for email backend errors
4. Test with: `python manage.py shell` → `from django.core.mail import send_mail`

### Status transition errors
1. Check allowed transitions in `core/status/enums.py`
2. Custom validation in `core/status/services.py`) may reject
3. Review StatusLog for transition history

### Template not found
1. Ensure `templates/` in TEMPLATES DIRS
2. Clear Django template cache: restart dev server
3. Check template path matches view `template_name`

## 📚 File Reference

| File | Purpose |
|------|---------|
| core/status/enums.py | Define all status types |
| core/status/models.py | Mixin and audit logging |
| core/notifications/email.py | All email sending |
| core/notifications/events.py | Signal definitions |
| projects/models.py | Project with status |
| finance/models.py | Invoice with status |
| clients/models.py | Client creation events |
| website/views.py | Contact & Newsletter forms |
| settings.py | Email configuration |
| main/settings.py | Email configuration |

---

**Last Updated**: 21 Mar 2026
**Version**: 1.0 - Initial Refactor
