# 💰 Finance Module - Invoice & Proforma System

Professional invoice and proforma generation system for CGA Backend with PDF support, automated workflows, and financial reporting.

## ✨ Features

### 📄 Document Generation
- **Professional Invoices** - Auto-numbered (INV-YYYY-MM-XXXXX)
- **Proforma Invoices** - Preliminary quotes with expiry dates
- **PDF Export** - Beautiful, print-ready documents
- **Bulk Processing** - Generate multiple PDFs at once
- **Email Delivery** - Send invoices as PDF attachments

### 💳 Payment Tracking
- **Payment Recording** - Track all payments received
- **Payment Methods** - Cash, bank transfer, mobile money, etc.
- **Status Tracking** - Draft, issued, paid, overdue states
- **Client Balance** - Know who owes money

### 📊 Financial Reporting
- **Dashboard Metrics** - Revenue, pending, overdue amounts
- **Client Statistics** - Revenue per client, invoice count
- **Monthly Analysis** - Revenue trends over time
- **Top Clients** - Best paying customers

### 🔄 Workflow Automation
- **Auto-Number Generation** - Unique invoice/proforma numbers
- **Proforma → Invoice** - Convert quotes to invoices
- **Payment Status** - Automatically track payment status
- **Expiry Tracking** - Alert on expired proformas

## 🚀 Quick Start

### 1. Install PDF Library
```bash
pip install weasyprint
```

### 2. Create Tables
```bash
python manage.py migrate finance
```

### 3. Generate Invoice PDF
```python
from finance.models import Invoice
from finance.pdf_generator import InvoicePDFGenerator

invoice = Invoice.objects.first()
generator = InvoicePDFGenerator()
pdf = generator.generate_invoice_pdf(invoice)
```

## 📚 Documentation

| Document | Purpose |
|----------|---------|
| **FINANCE_QUICK_START.md** | Get started in 5 minutes |
| **FINANCE_INVOICE_SETUP.md** | Complete setup & API reference |
| **FINANCE_REQUIREMENTS.md** | Installation & dependencies |
| **FINANCE_IMPLEMENTATION_SUMMARY.md** | Overview & architecture |

## 📁 What's New

### Core Files
```
finance/
├── proforma.py           # Proforma invoice model
├── pdf_generator.py      # PDF generation service
├── services.py           # Business logic (Invoice, Proforma, Report services)
├── views.py              # Web views (list, detail, download, email)
├── urls.py               # URL routing
└── management/commands/  # Bulk generation scripts
    ├── generate_invoices.py
    └── generate_proformas.py
```

### Templates
```
templates/finance/
├── invoice_pdf.html      # Professional invoice PDF
├── proforma_pdf.html     # Professional proforma PDF
└── (list/detail templates - to be created)
```

## 🎯 Available Services

### InvoiceService
```python
from finance.services import InvoiceService

InvoiceService.generate_invoice_number()           # INV-YYYY-MM-XXXXX
InvoiceService.get_ovverdue_invoices()
InvoiceService.get_client_invoice_statistics(client)
InvoiceService.mark_invoice_as_paid(invoice, user)
InvoiceService.get_revenue_by_period(start, end)
```

### ProformaService
```python
from finance.services import ProformaService

ProformaService.generate_proforma_number()         # PF-YYYY-MM-XXXXX
ProformaService.get_expired_proformas()
ProformaService.get_pending_proformas(client)
ProformaService.convert_proforma_to_invoice(pf, user)
```

### FinanceReportService
```python
from finance.services import FinanceReportService

FinanceReportService.get_dashboard_summary()
FinanceReportService.get_monthly_revenue()
FinanceReportService.get_top_clients(limit=10)
```

## 🔗 Available URLs

```
/finance/dashboard/                    - Dashboard
/finance/invoices/                     - List invoices
/finance/invoices/<id>/                - Invoice detail
/finance/invoices/<id>/pdf/            - Download PDF
/finance/invoices/<id>/send/           - Send email
/finance/invoices/<id>/payment/        - Record payment
/finance/proformas/                    - List proformas
/finance/proformas/<id>/               - Proforma detail
/finance/proformas/<id>/pdf/           - Download PDF
/finance/proformas/<id>/convert/       - Convert to invoice
```

## ⚙️ Management Commands

```bash
# Invoice PDF generation
python manage.py generate_invoices [--days 7] [--client-id 5] [-v 2]

# Proforma PDF generation
python manage.py generate_proformas [--not-converted] [--client-id 3]
```

## 💡 Use Cases

### Workflow 1: Issue Invoice
1. Create invoice with auto-generated number
2. Download PDF for preview
3. Send to client via email
4. Record payment when received

### Workflow 2: Proforma to Invoice
1. Create and send proforma quote
2. Client approves
3. Convert proforma to official invoice
4. Client pays invoice

### Workflow 3: Batch Operations
1. Select multiple invoices
2. Generate all PDFs at once
3. Send bundled emails
4. Track batch status

## 🔧 Configuration

### Settings
```python
# main/settings.py
INSTALLED_APPS = ['finance', ...]

COMPANY_ADDRESS = 'Your Address'
COMPANY_WEBSITE = 'Your Website'
```

### URLs
```python
# main/urls.py
urlpatterns = [path('finance/', include('finance.urls')), ...]
```

### Database
```bash
python manage.py migrate finance
```

## 📊 Key Metrics

### Finance Dashboard Shows
- 📈 Total revenue (paid invoices)
- ⏳ Pending revenue (issued invoices)
- ⚠️ Overdue revenue
- 📋 Invoice counts by status
- 💰 Top clients
- 📅 Monthly revenue trends

## 🎬 Example: Create & Send Invoice

```python
from finance.models import Invoice
from finance.services import InvoiceService
from finance.pdf_generator import InvoicePDFGenerator
from datetime import timedelta
from django.utils import timezone

# 1. Create invoice with auto-number
invoice = Invoice.objects.create(
    invoice_number=InvoiceService.generate_invoice_number(),
    client=client,
    amount=1000.00,
    tax_rate=19,
    issue_date=timezone.now().date(),
    due_date=timezone.now().date() + timedelta(days=30),
)

# 2. Generate PDF
generator = InvoicePDFGenerator()
pdf = generator.generate_invoice_pdf(invoice)

# 3. Send email with attachment
from django.core.mail import EmailMessage

email = EmailMessage(
    subject=f'Invoice {invoice.invoice_number}',
    body='Please find attached your invoice.',
    from_email='newsletter@codegrowthalive.com',
    to=[client.email],
)
email.attach(f'invoice_{invoice.invoice_number}.pdf', pdf.getvalue(), 'application/pdf')
email.send()

# 4. Record when paid
payment = InvoiceService.mark_invoice_as_paid(invoice, user=request.user)
```

## 🔐 Security

- ✅ All views require authentication (`@login_required`)
- ✅ Payment changes logged to database
- ✅ Sensitive data protected
- ✅ User tracking on all operations

## 📦 Requirements

- **Required**: Django 4.0+, weasyprint (or reportlab)
- **Optional**: celery, redis (for async email)

See `FINANCE_REQUIREMENTS.md` for complete setup.

## 🐛 Troubleshooting

See `FINANCE_REQUIREMENTS.md` for:
- PDF library installation issues
- System dependency problems
- Verification steps
- Performance optimization

## 📚 Learn More

1. **Start Here** → `FINANCE_QUICK_START.md`
2. **Deep Dive** → `FINANCE_INVOICE_SETUP.md`
3. **Dependencies** → `FINANCE_REQUIREMENTS.md`
4. **Overview** → `FINANCE_IMPLEMENTATION_SUMMARY.md`

## 🎯 Next Steps

1. Install: `pip install weasyprint`
2. Migrate: `python manage.py migrate finance`
3. Read: `FINANCE_QUICK_START.md`
4. Build templates for list/detail views
5. Add email notifications

## 🎉 You Have

✅ Professional invoice generation  
✅ Proforma workflow automation  
✅ Bulk PDF processing  
✅ Financial reporting  
✅ Payment tracking  
✅ Email integration ready  

**Ready to use!** 🚀

---

**Questions?** Check the documentation files for detailed guides and examples.
