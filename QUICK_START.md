# CGA Backend Refactor - Quick Start Guide

## Installation & Setup

### 1. Activate Virtual Environment
```bash
source env/bin/activate
```

### 2. Install/Update Dependencies
```bash
pip install -r requirements.txt
```

### 3. Configure Email (Optional - Edit `main/settings.py`)

**For Development** (default - emails print to console):
- No configuration needed! Emails will print to the Django console output

**For Production** (SMTP):
Edit `main/settings.py` around line 150:
```python
EMAIL_BACKEND = 'django.core.mail.backends.smtp.EmailBackend'
EMAIL_HOST = 'smtp.gmail.com'
EMAIL_PORT = 587
EMAIL_HOST_USER = 'your-email@gmail.com'
EMAIL_HOST_PASSWORD = 'your-mailbox-password'
INFO_EMAIL = 'info@codegrowthalive.com'
DASHBOARD_URL = 'https://yourdomain.com/dashboard/'
```

### 4. Run Migrations
```bash
python manage.py migrate
```

### 5. Create Superuser (if not exists)
```bash
python manage.py createsuperuser
```

### 6. Start Development Server
```bash
python manage.py runserver
```

## Accessing the System

### Public Website
- **Homepage**: http://localhost:8000/
- **About**: http://localhost:8000/about/
- **Services**: http://localhost:8000/services/
- **Contact**: http://localhost:8000/contact/
- **Newsletter**: Link on homepage

### Internal Dashboard
- **Dashboard**: http://localhost:8000/dashboard/
  - Requires login
  - Shows stats and recent activity

### Django Admin
- **Admin**: http://localhost:8000/admin/
  - Browse all models
  - View StatusLog audit trail
  - Manage users and groups

## Testing the System

### Test 1: View Status Log in Admin
1. Go to http://localhost:8000/admin/
2. Login with superuser
3. Find "Status Logs" in Core app section
4. Create a test project/invoice to see logs appear

### Test 2: Test Contact Form
1. Go to http://localhost:8000/contact/
2. Fill out and submit form
3. Check console output if using EMAIL_BACKEND=console
4. Or check your email if properly configured

### Test 3: Test Newsletter
1. Go to homepage http://localhost:8000/
2. Scroll down and look for newsletter signup
3. Submit email
4. Check console/email

### Test 4: Create Client/Project/Invoice
1. Go to http://localhost:8000/admin/
2. Create new Client → triggers email notification
3. Create new Project → triggers email notification
4. Create new Invoice → triggers email notification
5. Watch console or check email

## Database Access

### View Status Transitions
```python
python manage.py shell

from core.status.models import StatusLog
StatusLog.objects.all().order_by('-created_at')[:10]

# See transitions for specific object
from django.contrib.contenttypes.models import ContentType
from projects.models import Project

ct = ContentType.objects.get_for_model(Project)
project = Project.objects.first()
logs = StatusLog.objects.filter(content_type=ct, object_id=project.pk)
```

### Query by Status
```python
from projects.models import Project
from core.status.enums import ProjectStatus

# Get all active projects
active = Project.objects.filter(status=ProjectStatus.ACTIVE)

# Get all draft projects
drafts = Project.objects.filter(status=ProjectStatus.DRAFT)
```

### Change Status Programmatically
```python
project = Project.objects.first()

# This will validate and log the transition
project.set_status(
    ProjectStatus.ACTIVE,
    actor=request.user,  # optional
    reason="Started project"
)
```

## Troubleshooting

### Issue: "No module named 'core'"
**Fix**: Make sure `core` is in INSTALLED_APPS in settings.py ✓

### Issue: Email not sending
**Fix**: 
1. Set EMAIL_BACKEND to console for testing
2. Check `main/settings.py` has the correct SMTP credentials
3. Look for errors in terminal output

### Issue: Templates not found
**Fix**: 
1. Restart development server
2. Check TEMPLATES DIRS includes 'templates'
3. Verify template files exist

### Issue: Status transition rejected
**Fix**: Not all transitions are allowed. Check:
- `core/status/enums.py` for TRANSITIONS map
- Current status in admin
- Custom validation rules in `core/status/services.py`

## Key Files to Edit

| Task | File |
|------|------|
| Add new status type | core/status/enums.py |
| Customize emails | templates/emails/*.html |
| Add dashboard page | templates/dashboard/*.html |
| Change notification logic | core/notifications/email.py |
| Add status validation | core/status/services.py |
| Configure email | main/settings.py |

## Next Steps

1. **Set up email** - Configure your email provider
2. **Test forms** - Submit contact and newsletter
3. **Create test data** - Add clients, projects, invoices
4. **Review dashboard** - Check styling and data
5. **Continue Phase 2** - Implement remaining dashboard modules

## Useful Commands

```bash
# Check system
python manage.py check

# Create migrations
python manage.py makemigrations

# Apply migrations
python manage.py migrate

# Access shell
python manage.py shell

# Create superuser
python manage.py createsuperuser

# Collect static files
python manage.py collectstatic

# Run tests (when created)
python manage.py test
```

## Support Files
- Full documentation: `REFACTOR_IMPLEMENTATION.md`
- Email configuration now lives directly in `main/settings.py`
- Database schema: Check Django admin
- Status reference: `core/status/enums.py`

---

**Ready to go!** Start the server and test the system. 🚀
