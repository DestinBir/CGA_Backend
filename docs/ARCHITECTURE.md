# Architecture

Django renders every page. HTMX updates parts of a page, Alpine.js handles small interactions and Chart.js draws charts. Node is used only to compile Tailwind and copy browser libraries into `static/vendor`; the server does not need it.

```
Browser ── Nginx or cPanel ── Gunicorn or Passenger ── Django ── MySQL/MariaDB (or SQLite)
Partner products ── /api/v1/ (API key) ───────────────┘   │
                                                          └── Redis ── Celery worker + beat ── e-mail, webhooks
```

## Folders

| Folder | Content |
|---|---|
| `apps/` | Every application, original and new |
| `main/` | Settings, addresses, WSGI, Celery |
| `templates/`, `static/` | Pages; styles, scripts and images (`static/src` is the source of `static/dist`) |
| `tests/` | ERP tests. The original applications keep theirs beside their code. |
| `docs/`, `docs/audits/` | This documentation; earlier audit reports (they quote the old paths, without `apps/`) |
| `deploy/`, `requirements/`, `scripts/` | Server files, dependencies, asset build |
| `archive/` | Unused files kept for reference. Its databases are not versioned. |
| `media/`, `staticfiles/`, `logs/`, `tmp/`, `env/`, `node_modules/` | Produced locally, not versioned |

In Python, import from `apps.<name>`: `from apps.finance.models import Invoice`. Model labels stay short (`finance.Invoice`), and so do table names.

## Two generations of code

| Where | What |
|---|---|
| `apps/accounts` `apps/clients` `apps/finance` `apps/projects` `apps/internships` `apps/services` `apps/startups` `apps/website` `apps/dashboard` `apps/core` | The original applications. Their tables, addresses and screens still work. |
| The other folders of `apps/` | The ERP modules. They refer to the original records (client, project, invoice, intern) and never copy them. |

Two folders have a different app label, to avoid clashes: `apps/integrations` is `api_management`, `apps/interns` is `intern_ops`.

## The resource engine

Most back-office screens are declared, not written. A class in a module's `resources.py` states the model, columns, filters, fields and actions. `apps/erp` then provides the list, search, sorting, form, detail page, board, calendar and exports. Every entry point passes through the same permission check, row scoping and audit trail, so a module cannot forget one of them.

```python
@register
class SupplierResource(Base):
    model, slug, noun, icon = Supplier, 'suppliers', 'supplier', 'fa-truck'
    list_display = ('name', 'email', 'is_active')
    search_fields = ('name', 'email')
    fields = ('name', 'email', 'phone', 'is_active')
```

Business rules live in `services.py`: approvals, postings, renewals, certificates. Screens, API and background tasks call the same functions.

### Add a module

1. Create `apps/<name>` with models and a migration, and add it to `INSTALLED_APPS`.
2. Write rules in `services.py`, then declare the screens in `resources.py` with `register_module` and `@register`.
3. Add its rights to the roles in `apps/access/catalog.py` (`LEGACY`). `migrate` creates the permissions.
4. Add tests, then run `python manage.py erp_docs`.

## Access decision

`apps/access/services.py: can(user, permission, record)` answers every question, in this order: refusal on the person, rule on the record, grant on the person, role. A superuser passes. Django's own `has_perm` goes through it too.

## Accounting

An invoice, payment or expense saved anywhere is posted to a double-entry ledger by `apps/accounting/documents.py`. Posted entries are never edited: a change writes a reversal and a new entry. Amounts are kept in USD, with the original currency and rate. A nightly task compares documents with the ledger, and `manage.py sync_ledger --check` does it on demand.

## Settings

| Module | Use |
|---|---|
| `main.settings` | Driven by the environment. Default for `manage.py`, WSGI and Passenger. |
| `main.settings.production` | Forces debug off and refuses to start without a strong key and allowed hosts. |
| `main.settings.development`, `main.settings.testing` | Local work, tests |

Values in `.env` win over shell variables. `CGA_ENV_FILE` names another file.

## Scheduled tasks

Defined in `main/celery.py`: team reports, overdue invoices, newsletters due, expired records, ledger check, subscription renewals, API log purge, deadline reminders, webhook delivery, integration checks. Run exactly one beat process.

## Public site

One stylesheet, `static/dist/public.css`, built from `static/src/public.css`, and one script, `static/js/public-site.js`. The animated grid in page headers is drawn on a canvas, so it weighs nothing to download. All motion stops when the visitor's system asks for reduced motion.

After editing a template class or a file in `static/src`: `npm ci && npm run build`. The compiled files are versioned.
