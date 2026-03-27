# Production-Ready Dynamic Dashboard URL Setup

## Overview
Dashboard URLs are now **dynamically generated** from environment variables, supporting both development and production seamlessly.

## Architecture

### Key Components

1. **`core/utils/url.py`** - URL utilities
   - `get_dashboard_domain()` - Reads from environment or settings
   - `get_dashboard_url(path)` - Builds URLs dynamically
   - `build_absolute_dashboard_url(model)` - For model instances

2. **`main/settings.py`** - Configuration
   - `DASHBOARD_DOMAIN` - Set via environment variable

3. **`core/notifications/email.py`** - Email integration
   - All email functions use `get_dashboard_url()`
   - Works without request context

### Configuration Priority

```
Environment Variable (DASHBOARD_DOMAIN)
    ↓
Django Setting (DASHBOARD_DOMAIN)
    ↓
Fallback (http://localhost:8000)
```

## Usage

### Development (No Setup Required)

```python
from core.utils.url import get_dashboard_url

# Automatically uses http://localhost:8000
url = get_dashboard_url('clients/1/')
# Result: http://localhost:8000/dashboard/clients/1/
```

### Production (One Environment Variable)

**Setup** - Set environment variable on server:

```bash
# Linux/Mac - add to ~/.bashrc or .env file
export DASHBOARD_DOMAIN=https://api.codegrowthalive.com

# Or in Docker
ENV DASHBOARD_DOMAIN=https://api.codegrowthalive.com

# Or in systemd service
Environment=DASHBOARD_DOMAIN=https://api.codegrowthalive.com
```

**Configuration** - Settings automatically picks it up:

```python
# main/settings.py (no changes needed)
DASHBOARD_DOMAIN = os.environ.get('DASHBOARD_DOMAIN', 'http://localhost:8000')
```

**Usage** - Identical in both environments:

```python
# Same code works everywhere
from core.utils.url import get_dashboard_url

url = get_dashboard_url('invoices/42/')
# Development: http://localhost:8000/dashboard/invoices/42/
# Production:  https://api.codegrowthalive.com/dashboard/invoices/42/
```

## API Reference

### `get_dashboard_url(path='')`

**Purpose**: Builds complete dashboard URLs with proper domain

**Parameters**:
- `path` (str, optional) - Path after `/dashboard/` (e.g., `'clients/1/'`)

**Returns**: Full dashboard URL as string

**Examples**:

```python
from core.utils.url import get_dashboard_url

# Base dashboard
get_dashboard_url()
# → 'http://localhost:8000/dashboard/'

# Specific resource
get_dashboard_url('clients/123/')
# → 'http://localhost:8000/dashboard/clients/123/'

# Dynamic resource using variables
get_dashboard_url(f'invoices/{invoice.id}/')
# → 'http://localhost:8000/dashboard/invoices/5/'
```

### `get_dashboard_domain()`

**Purpose**: Returns the configured dashboard domain without `/dashboard/` path

**Returns**: Domain string (e.g., `'https://api.example.com'`)

**Examples**:

```python
from core.utils.url import get_dashboard_domain

domain = get_dashboard_domain()
# → 'http://localhost:8000' (development)
# → 'https://api.codegrowthalive.com' (production)
```

### `build_absolute_dashboard_url(model_instance, resource_type=None)`

**Purpose**: Builds URLs for Django model instances with auto-pluralization

**Parameters**:
- `model_instance` - Django model instance
- `resource_type` (str, optional) - Override resource name (e.g., `'contacts'`)

**Returns**: Full dashboard URL to the resource

**Examples**:

```python
from core.utils.url import build_absolute_dashboard_url

# Auto-derive from model
build_absolute_dashboard_url(client)
# → 'http://localhost:8000/dashboard/clients/1/'

# Custom resource name
build_absolute_dashboard_url(message, 'contacts')
# → 'http://localhost:8000/dashboard/contacts/5/'
```

## Email Notifications

All email sending functions automatically use dynamic URLs:

```python
from core.notifications.email import send_new_client_notification

# Automatically includes correct dashboard URL  
send_new_client_notification(client)
# Email context gets: dashboard_url = get_dashboard_url(f'clients/{client.id}/')
```

**Functions Updated**:
- `send_new_client_notification()`
- `send_new_project_notification()`
- `send_new_invoice_notification()`
- `notify_contact_received()`

## Deployment Checklist

### For Localhost/Development
- ✅ No configuration needed
- ✅ Default: `http://localhost:8000`
- ✅ Test: `python manage.py shell`

### For Staging
1. Set environment variable:
   ```bash
   export DASHBOARD_DOMAIN=https://staging-api.codegrowthalive.com
   ```
2. Restart application
3. Verify: Check email notifications include correct domain

### For Production
1. **Set environment variable** on server:
   ```bash
   export DASHBOARD_DOMAIN=https://api.codegrowthalive.com
   ```

2. **In systemd service** file (`/etc/systemd/system/cga.service`):
   ```ini
   [Service]
   Environment=DASHBOARD_DOMAIN=https://api.codegrowthalive.com
   ExecStart=/path/to/venv/bin/gunicorn main.wsgi
   ```

3. **In Docker** (Dockerfile):
   ```dockerfile
   ENV DASHBOARD_DOMAIN=https://api.codegrowthalive.com
   ```

4. **In nginx** (reverse proxy config):
   ```nginx
   location / {
       proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
       proxy_set_header Host $host;
       proxy_pass http://app;
   }
   ```

5. **Restart/redeploy** and verify emails contain correct URLs

## Environment Variables Summary

| Variable | Value | Example |
|----------|-------|---------|
| `DASHBOARD_DOMAIN` | Base domain without path | `https://api.codegrowthalive.com` |
| | | `http://localhost:8000` |

## Testing

### Verify Configuration

```bash
# In Django shell
python manage.py shell

# Test locally
from core.utils.url import get_dashboard_url
get_dashboard_url('test/')
# Should show: http://localhost:8000/dashboard/test/
```

### Test Email URLs

```python
# Check what URL gets sent in emails
from core.notifications.email import send_new_client_notification
from clients.models import Client

client = Client.objects.first()
send_new_client_notification(client)
# Check email - dashboard_url should be correct domain
```

### Test Environment Override

```bash
# Temporarily override for testing
export DASHBOARD_DOMAIN=https://production.example.com
python manage.py shell
from core.utils.url import get_dashboard_url
get_dashboard_url()
# Should show: https://production.example.com/dashboard/
```

## Benefits

✅ **No hardcoding** - Single environment variable controls all URLs  
✅ **Works everywhere** - Development, staging, production  
✅ **Request-independent** - Works in emails, async tasks, CLI  
✅ **Easy deployment** - Just set one environment variable  
✅ **Backward compatible** - Existing templates work unchanged  
✅ **Smart defaults** - Falls back to localhost automatically  

## Troubleshooting

### URLs Still using localhost in production

**Check 1**: Environment variable is set
```bash
echo $DASHBOARD_DOMAIN  # Should show production URL
```

**Check 2**: Application restarted after setting variable
```bash
systemctl restart cga  # Or your service name
```

**Check 3**: Verify setting in running process
```bash
python manage.py shell
from django.conf import settings
print(settings.DASHBOARD_DOMAIN)
```

### URLs have wrong domain in emails

**Solution**: Check environment variable has no trailing/leading spaces
```bash
# ❌ Wrong
export DASHBOARD_DOMAIN= https://example.com

# ✅ Correct
export DASHBOARD_DOMAIN=https://example.com
```
