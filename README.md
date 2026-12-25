# Code Growth Alive — Platform

![Python](https://img.shields.io/badge/Python-3.x-3776AB?logo=python&logoColor=white)
![Django](https://img.shields.io/badge/Django-092E20?logo=django&logoColor=white)
![Celery](https://img.shields.io/badge/Celery-Redis-37814A?logo=celery&logoColor=white)

The web platform of **[Code Growth Alive](https://codegrowthalive.com)**: the public company website plus the internal tools used to run the company —
clients, projects, finance and the internship programme — in one Django project.

## Modules

The applications live in [`apps/`](apps/). The table lists the first ones; [docs/MODULES.md](docs/MODULES.md) describes the ERP modules added since.

| App | Responsibility |
| --- | --- |
| `website` | Public site: services, portfolio, company pages |
| `services` | Service catalogue |
| `accounts` | Authentication and staff accounts (two-factor login, limited sign-in attempts) |
| `dashboard` | Internal dashboard |
| `clients` | Client records |
| `projects` | Client projects |
| `finance` | Invoicing and accounting (SYSCOHADA/OHADA), document numbering, PDF export |
| `internships` | Internship applications, tracking and certificates |
| `core`, `main` | Shared utilities, settings and URL routing |

## Local setup

```bash
git clone https://github.com/DestinBir/CGA_Backend.git
cd CGA_Backend
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
export DJANGO_SECRET_KEY="change-me"
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver
```

Background jobs (emails, PDFs) run on Celery with Redis — helper scripts are in [`deploy/`](deploy/).

## Deployment

Served through Phusion Passenger (`passenger_wsgi.py`, `.htaccess`) or any Procfile-based host (`Procfile`).

## Audits

- [Current security status](docs/SECURITY.md)
- [Earlier security audit](docs/audits/AUDIT_SECURITE.md)
- [Finance module audit](docs/audits/RAPPORT_AUDIT_FINANCE.md)
- [Users, jobs & internships audit](docs/audits/RAPPORT_AUDIT_UTILISATEURS_EMPLOIS_STAGES.md)

---

Proprietary — © Code Growth Alive. All rights reserved.
