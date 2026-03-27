# Finance Module - Invoice & Proforma Generation Complete Setup

## Overview
Complete invoice and proforma invoice generation system with:
- ✅ Professional PDF generation (WeasyPrint/ReportLab)
- ✅ Bulk invoice and proforma processing
- ✅ Email delivery with PDF attachments
- ✅ Payment tracking and recording
- ✅ Comprehensive financial reporting
- ✅ Automatic invoice number generation
- ✅ Proforma to Invoice conversion workflow

## Architecture

### Models

#### Invoice (Existing - Enhanced)
```python
invoice = Invoice.objects.create(
    invoice_number='INV-2026-03-00001',  # Auto-generated
    client=client,
    project=project,
    amount=1000.00,
    tax_rate=19,  # 19% VAT
    issue_date=today,
    due_date=today + timedelta(days=30),
    status=InvoiceStatus.DRAFT,
    notes='Payment terms: Net 30'
)
```

#### Proforma (New)
```python
from finance.proforma import Proforma

proforma = Proforma.objects.create(
    proforma_number='PF-2026-03-00001',  # Auto-generated
    client=client,
    project=project,
    amount=1000.00,
    tax_rate=19,
    currency='USD',
    issue_date=today,
    expiry_date=today + timedelta(days=7),
    description='Development of mobile app',
    notes='Standard web development terms apply'
)
```

#### Payment (Existing)
```python
payment = Payment.objects.create(
    invoice=invoice,
    client=client,
    amount=1000.00,
    payment_method='bank_transfer',
    payment_date=today,
    reference='TRANSFER123'
)
```

### PDF Generation

**Supported Engines**:
- **WeasyPrint** (recommended) - HTML/CSS to PDF, professional output
- **ReportLab** (fallback) - Programmatic PDF generation

**Installation**:

```bash
# Option 1: WeasyPrint (recommended)
pip install weasyprint

# Option 2: ReportLab (fallback)
pip install reportlab

# Both can be installed together
pip install weasyprint reportlab
```

## Usage Examples

### 1. Generate Invoice PDF

```python
from finance.pdf_generator import InvoicePDFGenerator
from finance.models import Invoice

# Get invoice
invoice = Invoice.objects.get(id=1)

# Generate PDF
generator = InvoicePDFGenerator(
    company_name='Code Growth Alive',
    company_email='newsletter@codegrowthalive.com',
    company_website='https://codegrowthalive.com'
)
pdf = generator.generate_invoice_pdf(invoice)

# Save to file
with open(f'invoice_{invoice.invoice_number}.pdf', 'wb') as f:
    f.write(pdf.read())

# Or send via HTTP
response = HttpResponse(pdf, content_type='application/pdf')
response['Content-Disposition'] = f'attachment; filename="invoice_{invoice.invoice_number}.pdf"'
return response
```

### 2. Generate Proforma PDF

```python
from finance.proforma import Proforma

# Get proforma
proforma = Proforma.objects.get(id=1)

# Generate PDF
pdf = generator.generate_proforma_pdf(proforma)
```

### 3. Bulk PDF Generation

```python
from finance.pdf_generator import BulkPDFGenerator

# Get invoices to generate
invoices = Invoice.objects.filter(status='ISSUED')[:10]

# Generate all PDFs
bulk_gen = BulkPDFGenerator()
results = bulk_gen.generate_invoice_batch(invoices)

# Check results
for invoice_id, result in results.items():
    if result['success']:
        print(f"✓ Generated: {result['filename']}")
    else:
        print(f"✗ Error: {result['error']}")
```

### 4. Management Commands

**Generate invoices in bulk**:
```bash
# Generate PDFs for invoices issued in last 7 days
python manage.py generate_invoices

# For specific client
python manage.py generate_invoices --client-id 5

# For specific status
python manage.py generate_invoices --status ISSUED

# Save to specific directory
python manage.py generate_invoices --output-dir /var/invoices/

# Verbose output
python manage.py generate_invoices -v 2
```

**Generate proformas in bulk**:
```bash
# Generate PDFs for proformas created in last 7 days
python manage.py generate_proformas

# Only non-converted proformas
python manage.py generate_proformas --not-converted

# Specific client
python manage.py generate_proformas --client-id 3
```

### 5. Service Methods

**Invoice Service**:
```python
from finance.services import InvoiceService

# Generate invoice number
invoice_number = InvoiceService.generate_invoice_number()
# → 'INV-2026-03-00001'

# Get overdue invoices
overdue = InvoiceService.get_ovverdue_invoices()

# Calculate client revenue
revenue = InvoiceService.calculate_client_total_revenue(client)

# Get client statistics
stats = InvoiceService.get_client_invoice_statistics(client)
# {
#     'total_invoices': 10,
#     'paid_invoices': 8,
#     'pending_invoices': 2,
#     'total_amount': 10000.00,
#     'paid_amount': 8000.00,
#     'overdue_amount': 500.00
# }

# Mark invoice as paid
payment = InvoiceService.mark_invoice_as_paid(
    invoice,
    payment_amount=1000.00,
    payment_method='bank_transfer',
    user=request.user
)

# Get revenue for period
stats = InvoiceService.get_revenue_by_period(start_date, end_date, client=None)
```

**Proforma Service**:
```python
from finance.services import ProformaService

# Generate proforma number
pf_number = ProformaService.generate_proforma_number()
# → 'PF-2026-03-00001'

# Get expired proformas
expired = ProformaService.get_expired_proformas()

# Get pending proformas
pending = ProformaService.get_pending_proformas(client=None)

# Convert proforma to invoice
invoice = ProformaService.convert_proforma_to_invoice(proforma, user)

# Get client statistics
stats = ProformaService.get_client_proforma_statistics(client)
```

**Finance Report Service**:
```python
from finance.services import FinanceReportService

# Get dashboard summary
summary = FinanceReportService.get_dashboard_summary()
# {
#     'total_revenue': 50000.00,
#     'pending_revenue': 5000.00,
#     'overdue_revenue': 500.00,
#     'invoice_count': {...}
# }

# Get monthly revenue
monthly = FinanceReportService.get_monthly_revenue()

# Get top clients
top_clients = FinanceReportService.get_top_clients(limit=10)
```

## Views and URLs

### Available URLs

```python
# Finance Dashboard
GET  /finance/dashboard/

# Invoices
GET  /finance/invoices/                    # List invoices
GET  /finance/invoices/<id>/               # Invoice details
GET  /finance/invoices/<id>/pdf/           # Download PDF
POST /finance/invoices/<id>/send/          # Send via email
POST /finance/invoices/<id>/payment/       # Record payment

# Proformas
GET  /finance/proformas/                   # List proformas
GET  /finance/proformas/<id>/              # Proforma details
GET  /finance/proformas/<id>/pdf/          # Download PDF
POST /finance/proformas/<id>/convert/      # Convert to invoice
```

### Filtering

**Invoice List** - URL parameters:
```
?status=ISSUED          # Filter by status
?client=5               # Filter by client ID
?search=INV-2026        # Search by number or client
```

**Proforma List** - URL parameters:
```
?status=ISSUED          # Filter by status
?search=PF-2026         # Search by number or client
```

## Templates

### Invoice PDF Template
- Location: `templates/finance/invoice_pdf.html`
- Contains: Header, company info, client info, dates, line items, totals, notes
- Professional styling with CSS
- WeasyPrint/ReportLab compatible

### Proforma PDF Template
- Location: `templates/finance/proforma_pdf.html`
- Includes: "Pro-Forma" badge and expiry notice
- Professional styling
- Distinct from invoice design

### Dashboard Template (List/Detail)
- Location: `templates/finance/invoice_list.html`
- Location: `templates/finance/invoice_detail.html`
- Location: `templates/finance/proforma_list.html`
- Location: `templates/finance/proforma_detail.html`
- Location: `templates/finance/dashboard.html`

## Email Integration

### Send Invoice via Email

```python
from django.core.mail import EmailMessage
from finance.pdf_generator import InvoicePDFGenerator

# Generate PDF
generator = InvoicePDFGenerator()
pdf = generator.generate_invoice_pdf(invoice)

# Create email
email = EmailMessage(
    subject=f'Invoice {invoice.invoice_number}',
    body='Please find attached your invoice.',
    from_email='newsletter@codegrowthalive.com',
    to=[invoice.client.email],
)

# Attach PDF
email.attach(
    f'invoice_{invoice.invoice_number}.pdf',
    pdf.getvalue(),
    'application/pdf'
)

# Send
email.send()
```

## Configuration

### Settings

```python
# main/settings.py

# Company info for PDF generation
COMPANY_LOGO_PATH = '/path/to/logo.png'  # Optional
COMPANY_ADDRESS = 'Bukavu, DRC'
COMPANY_WEBSITE = 'https://codegrowthalive.com'

# Email configuration (already set)
INFO_EMAIL = 'info@codegrowthalive.com'
NEWSLETTER_EMAIL = 'newsletter@codegrowthalive.com'
DEFAULT_FROM_EMAIL = 'newsletter@codegrowthalive.com'
```

### Requirements

Add to `requirements.txt`:
```
# PDF Generation
weasyprint>=54.0          # HTML/CSS to PDF (recommended)
reportlab>=3.6.0          # Programmatic PDF (fallback)

# Email
django>=4.0
```

Install:
```bash
pip install -r requirements.txt
```

## Workflow Examples

### Example 1: Issue Invoice from Project

```python
from finance.models import Invoice
from finance.services import InvoiceService
from datetime import timedelta
from django.utils import timezone

# 1. Generate invoice number
invoice_number = InvoiceService.generate_invoice_number()

# 2. Create invoice
invoice = Invoice.objects.create(
    invoice_number=invoice_number,
    client=project.client,
    project=project,
    amount=project.budget,
    tax_rate=19,
    issue_date=timezone.now().date(),
    due_date=timezone.now().date() + timedelta(days=30),
    status='ISSUED',
    notes='Payment due within 30 days'
)

# 3. Send to client
# (see email integration above)

# 4. Record payment when received
payment = InvoiceService.mark_invoice_as_paid(
    invoice,
    payment_amount=invoice.total_amount,
    payment_method='bank_transfer',
    user=admin_user
)
```

### Example 2: Proforma Workflow

```python
from finance.proforma import Proforma
from finance.services import ProformaService

# 1. Create proforma quote
pf = Proforma.objects.create(
    proforma_number=ProformaService.generate_proforma_number(),
    client=client,
    amount=2000.00,
    tax_rate=19,
    issue_date=today,
    expiry_date=today + timedelta(days=7),
    description='Website redesign project',
    notes='Includes: Design, Development, Testing'
)

# 2. Send proforma to customer
# (generate PDF and email)

# 3. Mark as sent
pf.mark_as_sent()

# 4. Once approved, convert to invoice
invoice = ProformaService.convert_proforma_to_invoice(pf, user)

# 5. Invoice is now ready for payment tracking
```

### Example 3: Batch Generate and Email

```python
from finance.pdf_generator import BulkPDFGenerator
from finance.models import Invoice
from django.core.mail import EmailMessage

# 1. Get invoices to send
invoices = Invoice.objects.filter(status='ISSUED', sent_email=False)

# 2. Generate PDFs
bulk_gen = BulkPDFGenerator()
results = bulk_gen.generate_invoice_batch(invoices)

# 3. Send emails
for invoice_id, result in results.items():
    if result['success']:
        invoice = Invoice.objects.get(id=invoice_id)
        
        email = EmailMessage(
            subject=f'Invoice {invoice.invoice_number}',
            body=f'Dear {invoice.client.name},\n\nPlease find attached your invoice.',
            from_email='newsletter@codegrowthalive.com',
            to=[invoice.client.email],
        )
        
        email.attach(
            result['filename'],
            result['pdf'].getvalue(),
            'application/pdf'
        )
        
        email.send()
        invoice.sent_email = True
        invoice.save()
```

## Testing

### Test Invoice Generation

```python
from finance.models import Invoice
from finance.pdf_generator import InvoicePDFGenerator

# Create test invoice
invoice = Invoice.objects.create(
    invoice_number='TEST-001',
    client_id=1,
    amount=500.00,
    tax_rate=19,
    issue_date=today,
    due_date=today + timedelta(days=30)
)

# Generate PDF
generator = InvoicePDFGenerator()
pdf = generator.generate_invoice_pdf(invoice)

# Verify PDF was generated
assert pdf.getvalue() is not None
assert len(pdf.getvalue()) > 0
print(f"✓ Generated PDF: {len(pdf.getvalue())} bytes")
```

### CLI Test

```bash
# Check management commands
python manage.py generate_invoices --help
python manage.py generate_proformas --help

# Test generation
python manage.py generate_invoices --days 30 -v 2
python manage.py generate_proformas --not-converted -v 2
```

## Troubleshooting

### WeasyPrint Installation Issues

**On Ubuntu/Debian**:
```bash
sudo apt-get install libpoppler-cpp-dev libcairo2-dev libpango-1.0-0 libpango-cairo-1.0-0 libgdk-pixbuf2.0-0
pip install weasyprint
```

**On macOS**:
```bash
brew install cairo pango gdk-pixbuf libffi
pip install weasyprint
```

### PDF Generation Errors

**Check dependencies**:
```python
# In Django shell
python manage.py shell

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
```

## Performance Optimization

### Database Queries
- Use `.select_related()` for Invoice → Client, Project, User
- Use `.prefetch_related()` for Payments

### PDF Generation
- Cache generated PDFs if not changing
- Use ReportLab for simple bulk generation (faster)
- Use WeasyPrint for professional designs

### Email
- Use Celery for async email sending
- Batch email sending for multiple invoices

## Next Steps

1. **Create Dashboard Templates** - Build UI for invoice/proforma lists and details
2. **Add Email Notifications** - Integrate with email system for automatic sending
3. **Implement Recurring Invoices** - Auto-generate invoices on schedule
4. **Add Payment Reminders** - Automatic reminders for overdue invoices
5. **Export Reports** - Excel/CSV export of financial data
6. **Advanced Reporting** - Charts and analytics
