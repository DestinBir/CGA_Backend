# Finance Module - Quick Start Guide

## Installation (5 minutes)

### 1. Install PDF Dependencies

Choose one or both:

```bash
# Option A: WeasyPrint (recommended - better design support)
pip install weasyprint

# Option B: ReportLab (fallback - lightweight)
pip install reportlab

# Or both for maximum compatibility
pip install weasyprint reportlab
```

### 2. Update Django Settings

```python
# main/settings.py
INSTALLED_APPS = [
    # ...existing apps...
    'finance',  # Make sure it's included
]

# Add company info (optional but recommended)
COMPANY_ADDRESS = 'Bukavu, Democratic Republic of Congo'
COMPANY_WEBSITE = 'https://codegrowthalive.com'
```

### 3. Add URL Routing

```python
# main/urls.py
urlpatterns = [
    # ...existing urls...
    path('finance/', include('finance.urls')),
]
```

### 4. Create Database Tables

```bash
python manage.py migrate finance
```

## 5-Minute Usage Examples

### Generate Invoice PDF

```python
from finance.models import Invoice
from finance.pdf_generator import InvoicePDFGenerator

# Get existing invoice
invoice = Invoice.objects.first()

# Generate PDF
generator = InvoicePDFGenerator()
pdf = generator.generate_invoice_pdf(invoice)

# Save to file
with open(f'invoice_{invoice.invoice_number}.pdf', 'wb') as f:
    f.write(pdf.getvalue())
```

### Generate Proforma PDF

```python
from finance.proforma import Proforma
from finance.pdf_generator import InvoicePDFGenerator

# Get proforma
proforma = Proforma.objects.first()

# Generate PDF
generator = InvoicePDFGenerator()
pdf = generator.generate_proforma_pdf(proforma)
```

### Create Invoice with Auto-Number

```python
from finance.models import Invoice
from finance.services import InvoiceService
from datetime import timedelta
from django.utils import timezone

# Auto-generate number
invoice_number = InvoiceService.generate_invoice_number()

# Create invoice
invoice = Invoice.objects.create(
    invoice_number=invoice_number,  # e.g., 'INV-2026-03-00001'
    client_id=1,
    amount=1000.00,
    tax_rate=19,
    issue_date=timezone.now().date(),
    due_date=timezone.now().date() + timedelta(days=30),
)

print(f"✓ Created: {invoice}")
```

### Create Proforma with Auto-Number

```python
from finance.proforma import Proforma
from finance.services import ProformaService
from datetime import timedelta
from django.utils import timezone

# Auto-generate number
pf_number = ProformaService.generate_proforma_number()

# Create proforma
proforma = Proforma.objects.create(
    proforma_number=pf_number,  # e.g., 'PF-2026-03-00001'
    client_id=1,
    amount=2000.00,
    tax_rate=19,
    issue_date=timezone.now().date(),
    expiry_date=timezone.now().date() + timedelta(days=7),
    description='Website Development',
)

print(f"✓ Created: {proforma}")
```

### Convert Proforma to Invoice

```python
from finance.proforma import Proforma
from finance.services import ProformaService

# Get proforma
proforma = Proforma.objects.get(id=1)

# Convert to invoice
invoice = ProformaService.convert_proforma_to_invoice(proforma, user)

print(f"✓ Converted to: {invoice}")
```

### Record Payment

```python
from finance.models import Invoice
from finance.services import InvoiceService

# Get invoice
invoice = Invoice.objects.get(id=1)

# Record payment
payment = InvoiceService.mark_invoice_as_paid(
    invoice,
    payment_amount=invoice.total_amount,
    payment_method='bank_transfer',
    user=request.user
)

print(f"✓ Payment recorded: ${payment.amount}")
```

### Get Financial Statistics

```python
from finance.services import InvoiceService

# Client statistics
client = Client.objects.get(id=1)
stats = InvoiceService.get_client_invoice_statistics(client)

print(f"Total Invoices: {stats['total_invoices']}")
print(f"Paid: ${stats['paid_amount']}")
print(f"Pending: ${stats['pending_amount']}")
print(f"Overdue: ${stats['overdue_amount']}")
```

## Management Commands

### Generate Invoice PDFs

```bash
# Generate for last 7 days
python manage.py generate_invoices

# Generate for specific client
python manage.py generate_invoices --client-id 5

# Verbose output
python manage.py generate_invoices -v 2
```

### Generate Proforma PDFs

```bash
# Generate for last 7 days
python manage.py generate_proformas

# Only non-converted proformas
python manage.py generate_proformas --not-converted

# Specific client
python manage.py generate_proformas --client-id 3
```

## Available Endpoints

```
GET  /finance/dashboard/                   # Finance dashboard
GET  /finance/invoices/                    # List invoices
GET  /finance/invoices/1/                  # Invoice detail
GET  /finance/invoices/1/pdf/              # Download invoice PDF
POST /finance/invoices/1/send/             # Send via email
POST /finance/invoices/1/payment/          # Record payment
GET  /finance/proformas/                   # List proformas
GET  /finance/proformas/1/                 # Proforma detail
GET  /finance/proformas/1/pdf/             # Download proforma PDF
POST /finance/proformas/1/convert/         # Convert to invoice
```

## Services Summary

### InvoiceService
```python
from finance.services import InvoiceService

InvoiceService.generate_invoice_number()           # → 'INV-2026-03-00001'
InvoiceService.get_ovverdue_invoices()             # → QuerySet
InvoiceService.calculate_client_total_revenue()    # → Decimal
InvoiceService.get_client_invoice_statistics()     # → Dict
InvoiceService.mark_invoice_as_paid()              # → Payment
InvoiceService.get_revenue_by_period()             # → Dict
```

### ProformaService
```python
from finance.services import ProformaService

ProformaService.generate_proforma_number()         # → 'PF-2026-03-00001'
ProformaService.get_expired_proformas()            # → QuerySet
ProformaService.get_pending_proformas()            # → QuerySet
ProformaService.convert_proforma_to_invoice()      # → Invoice
ProformaService.get_client_proforma_statistics()   # → Dict
```

### FinanceReportService
```python
from finance.services import FinanceReportService

FinanceReportService.get_dashboard_summary()       # → Dict
FinanceReportService.get_monthly_revenue()         # → QuerySet
FinanceReportService.get_top_clients()             # → List
```

## Troubleshooting

### WeasyPrint Installation Issues

**Ubuntu/Debian**: 
```bash
sudo apt-get install libpoppler-cpp-dev libcairo2-dev
pip install weasyprint
```

**macOS**:
```bash
brew install cairo pango gdk-pixbuf
pip install weasyprint
```

### PDF Not Generating

```python
# Check which engine is available
python manage.py shell
>>> from weasyprint import HTML
>>> print("WeasyPrint available")
```

If neither is installed:
```bash
pip install weasyprint      # Recommended
# or
pip install reportlab       # Fallback
```

## Common Workflows

### Workflow 1: Issue Invoice

```python
from finance.models import Invoice
from finance.services import InvoiceService
from datetime import timedelta
from django.utils import timezone

# 1. Create invoice
invoice = Invoice.objects.create(
    invoice_number=InvoiceService.generate_invoice_number(),
    client=client,
    amount=project.budget,
    tax_rate=19,
    issue_date=timezone.now().date(),
    due_date=timezone.now().date() + timedelta(days=30),
    status='ISSUED'
)

# 2. Download/send PDF
generator = InvoicePDFGenerator()
pdf = generator.generate_invoice_pdf(invoice)

# 3. Record payment
payment = InvoiceService.mark_invoice_as_paid(invoice, user=request.user)
```

### Workflow 2: Proforma to Invoice

```python
from finance.proforma import Proforma
from finance.services import ProformaService

# 1. Create & send proforma
proforma = Proforma.objects.create(...)
pdf = generate_pdf(proforma)
send_email(proforma.client.email, pdf)

# 2. Convert to invoice
invoice = ProformaService.convert_proforma_to_invoice(proforma, user)

# 3. Mark as sent
invoice.status = 'ISSUED'
invoice.save()
```

## Next Steps

1. **View List**: Go to `/finance/invoices/` to see existing invoices
2. **Create Invoice**: Use admin panel or API to create invoice
3. **Download PDF**: Click PDF download link on invoice detail page
4. **Check Dashboard**: Go to `/finance/dashboard/` for summary

## Full Documentation

See `FINANCE_INVOICE_SETUP.md` for complete documentation including:
- Detailed API reference
- Advanced usage examples
- Email integration
- Performance optimization
- Testing
- Troubleshooting
