# Finance Module Requirements

Add these packages to your `requirements.txt` file:

```
# ============================================================================
# PDF Generation (for invoices and proformas) - Choose one or both
# ============================================================================

# Option 1: WeasyPrint (RECOMMENDED)
# HTML/CSS to PDF with professional design support
# Supports complex layouts, fonts, styling
# Better for business documents
weasyprint>=54.0

# Option 2: ReportLab (FALLBACK)
# Programmatic PDF generation library
# Lightweight, portable, good for simple PDFs
reportlab>=3.6.0

# Install both for maximum compatibility:
# weasyprint>=54.0
# reportlab>=3.6.0


# ============================================================================
# Optional Dependencies for WeasyPrint
# ============================================================================

# WeasyPrint system dependencies (install via OS package manager):
# Ubuntu/Debian:
#   sudo apt-get install libpoppler-cpp-dev libcairo2-dev libpango-1.0-0 libpango-cairo-1.0-0 libgdk-pixbuf2.0-0
#
# macOS:
#   brew install cairo pango gdk-pixbuf libffi
#
# Windows:
#   Use pre-built wheels or WSL (recommended)


# ============================================================================
# Core Django (should already be installed)
# ============================================================================
# Django>=4.0


# ============================================================================
# Optional: Email Enhancement
# ============================================================================
# django-celery-beat>=2.4.0  # For scheduled email sending
# celery>=5.2.0              # For async email processing
# redis>=4.0.0               # For task queue backend
```

## Installation Steps

### Quick Installation (WeasyPrint)
```bash
pip install weasyprint
```

### Full Installation (Both engines)
```bash
pip install weasyprint reportlab
```

### Check Installation
```bash
python manage.py shell
>>> from weasyprint import HTML
>>> print("✓ WeasyPrint installed")
>>> from reportlab import __version__
>>> print(f"✓ ReportLab {__version__} installed")
```

## System Dependencies

### Ubuntu / Debian
```bash
sudo apt-get update
sudo apt-get install -y \
    libpoppler-cpp-dev \
    libcairo2-dev \
    libpango-1.0-0 \
    libpango-cairo-1.0-0 \
    libgdk-pixbuf2.0-0 \
    libffi-dev

pip install weasyprint
```

### macOS
```bash
brew install cairo pango gdk-pixbuf libffi
pip install weasyprint
```

### Windows
Use one of:
1. WSL (Windows Subsystem for Linux) - Recommended
2. Pre-built wheels
3. Docker

## Minimal Requirements

**Absolutely Required**:
- Django (already installed)
- One PDF library (weasyprint OR reportlab)

**Recommended**:
- weasyprint (for professional designs)

**Optional** (for email automation):
- celery
- redis
- django-celery-beat

## Updated requirements.txt

```
# Core
Django>=4.0
python-decouple>=3.7

# Database
psycopg2-binary>=2.9.0

# API & REST
djangorestframework>=3.13.0
django-cors-headers>=3.11.0

# PDF Generation (REQUIRED for Finance module)
weasyprint>=54.0

# Optional PDF fallback
reportlab>=3.6.0

# Email (should already be installed)
django-anymail>=8.0.0

# Status & Notifications (already installed)
django-model-utils>=4.2.0

# Testing
pytest>=7.0.0
pytest-django>=4.5.0
factory-boy>=3.2.0

# Code Quality
flake8>=4.0.0
black>=22.0.0
isort>=5.10.0

# Development
django-debug-toolbar>=3.2.0
django-extensions>=3.1.0

# Production
gunicorn>=20.1.0
whitenoise>=6.0.0
```

## Verification

### Test PDF Generation
```bash
# In Django shell
python manage.py shell

from finance.models import Invoice
from finance.pdf_generator import InvoicePDFGenerator

invoice = Invoice.objects.first()
if invoice:
    generator = InvoicePDFGenerator()
    pdf = generator.generate_invoice_pdf(invoice)
    print(f"✓ Generated PDF: {len(pdf.getvalue())} bytes")
else:
    print("No invoices in database")
```

### Check Dependencies
```python
# Check which engines are available
import sys

try:
    from weasyprint import HTML
    print("✓ WeasyPrint available")
except ImportError:
    print("✗ WeasyPrint not installed")

try:
    from reportlab import __version__
    print(f"✓ ReportLab available: {__version__}")
except ImportError:
    print("✗ ReportLab not installed")

if WeasyPrint available but ReportLab not:
    print("Using WeasyPrint as primary PDF engine")
elif ReportLab available but WeasyPrint not:
    print("Using ReportLab as PDF engine")
elif both available:
    print("Using WeasyPrint (primary), ReportLab (fallback)")
else:
    print("ERROR: No PDF library installed!")
```

## Troubleshooting

### "No module named 'weasyprint'"
```bash
pip install weasyprint
```

### "ImportError: libpoppler.so not found"
```bash
# Ubuntu/Debian
sudo apt-get install libpoppler-cpp-dev

# macOS
brew install poppler
```

### "cairo.so not found"
```bash
# Ubuntu/Debian
sudo apt-get install libcairo2-dev

# macOS
brew install cairo
```

### WeasyPrint installation failures

**On Ubuntu**:
```bash
# Install all dependencies
sudo apt-get install -y \
    python3-dev \
    libpoppler-cpp-dev \
    libcairo2-dev \
    libpango-1.0-0 \
    libpango-cairo-1.0-0 \
    libgdk-pixbuf2.0-0 \
    libffi-dev \
    pkg-config

pip install --upgrade weasyprint
```

**On macOS**:
```bash
# Use Homebrew
brew install cairo pango gdk-pixbuf libffi pkg-config
pip install --upgrade weasyprint
```

**On Windows (using WSL)**:
```bash
# In WSL terminal
sudo apt-get update
sudo apt-get install -y libpoppler-cpp-dev libcairo2-dev
pip install weasyprint
```

## Next Steps

1. **Install PDF library**:
   ```bash
   pip install weasyprint
   ```

2. **Update requirements.txt** with the content above

3. **Run migrations**:
   ```bash
   python manage.py migrate finance
   ```

4. **Test PDF generation**:
   ```bash
   python manage.py shell < test_pdf_generation.py
   ```

5. **Read FINANCE_QUICK_START.md** for usage examples

## Performance Notes

- **WeasyPrint**: Slower but produces professional PDFs (recommended)
- **ReportLab**: Faster but simpler output (use as fallback)
- For batch generation: ReportLab faster, but WeasyPrint better quality
- Consider caching PDFs if generating same invoice multiple times

## Docker Setup (Optional)

```dockerfile
# Dockerfile
FROM python:3.10

RUN apt-get update && apt-get install -y \
    libpoppler-cpp-dev \
    libcairo2-dev \
    libpango-1.0-0 \
    libpango-cairo-1.0-0 \
    libgdk-pixbuf2.0-0

COPY requirements.txt .
RUN pip install -r requirements.txt
```

---

**Ready to install?**
```bash
pip install weasyprint
python manage.py migrate finance
```

**Done!** Your system is ready for invoice & proforma generation.
