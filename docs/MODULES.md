# Module inventory

Screens and operations are listed in [MODULE_SCREENS.md](MODULE_SCREENS.md).

| | Module | Code | What it covers |
|---|---|---|---|
| A | Executive dashboard | `apps/reporting/widgets.py`, `apps/dashboard` | Indicators, charts and lists by period, limited to what the person may see. Each person chooses and orders their widgets. |
| B | Organization | `apps/organization` | Company profile, branches, departments, positions, teams, chart, announcements, history |
| C | Access control | `apps/access` | Roles, additional roles, individual grants and refusals with expiry, rules per record, matrix, audit trail, sessions, two-factor |
| D | Human resources | `apps/hr` | Employees, contracts, documents, attendance, leave with approval, reviews, salary history, onboarding and exit |
| E | Recruitment | `apps/recruitment`, `apps/website` | Public offers and application form, pipeline, interviews, job offers answered by a private link |
| F | Finance and accounting | `apps/finance`, `apps/accounting` | Invoices, proformas, payments, expenses; ledger, periods, currencies, treasury, budgets, suppliers, payroll, approvals |
| G | Projects | `apps/projects`, `apps/work` | Projects, tasks and board, milestones, time, documents, activity, profitability |
| H | Software products | `apps/products` | B-Shule, ATLAS, KANSI: releases, environments, maintenance. B-Shule is a separate legal entity, so its subscriptions never reach CGA's books. |
| I | API management | `apps/integrations` | Clients, keys, scopes, quotas, logs, signed webhooks, integration status |
| J | Subscriptions | `apps/subscriptions` | Plans, customers, trials, renewals, usage billing, invoices, payments, suspension |
| K | Internships | `apps/internships`, `apps/interns` | Programmes, applications, cohorts, tasks, weekly reports, attendance, assessments, certificates |
| L | Training | `apps/training` | Programmes, courses, sessions, enrolment, results, certificates with public check and revocation |
| M | Communications | `apps/website`, `apps/communications` | Newsletters, audiences, templates, consent register, excluded addresses, bounces |
| N | Customer relations | `apps/clients`, `apps/crm` | Leads created from site forms, opportunities, proposals, contracts, follow-ups, partnerships |
| O | Documents | `apps/documents` | Categories, versions, confidentiality, access per person, expiry |
| P | Notifications | `apps/notifications` | In-app and e-mail, preferences by topic, deadline reminders |
| Q | Reports | `apps/reporting` | Reports by domain with period filters, exported to PDF, Excel and CSV |

## Replaced or removed

| Before | Now | Why |
|---|---|---|
| Background video on the home page | Animated canvas | Several megabytes less on slow connections. The video files are still in `static/videos`. |
| Several public stylesheets | `static/dist/public.css` | They overrode one another. The old files (`public-site.css`, `public-theme.css`, `ui-fixes.css`, `website-home.css`, `system-pages.css`) are kept, but no public page loads them. |
| Consent box that accepted by itself after 10 seconds | Accept or Refuse; refusing stops visit counting | Silence is not consent |
| Service worker registration | Removed | It always failed. `static/js/sw.js` is unused. |
| "Useful (0)" buttons on reviews, last sign-in dates on team pages | Removed | The first did nothing; the second disclosed private information |
| `main/settings.py` | `main/settings/` package | Same behaviour, plus a strict production module |

`apps/services/urls.py` and `templates/services/` existed before but are not connected to any address; the dashboard has its own service screens.
