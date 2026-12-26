# Tests

```bash
pip install -r requirements/development.txt
python manage.py test --settings=main.settings.testing          # everything
pytest tests                                                    # ERP suites, with pytest
```

To go faster, run suites side by side, each with its own database file:

```bash
CGA_TEST_DATABASE=/dev/shm/a.sqlite3 python manage.py test --settings=main.settings.testing apps.finance apps.projects &
CGA_TEST_DATABASE=/dev/shm/b.sqlite3 python manage.py test --settings=main.settings.testing tests apps.dashboard & wait
```

Tests send no e-mail and call no outside service: webhooks, geolocation and integrations use test doubles.

## Demonstration data

For local use only: the command refuses to run when `DEBUG` is off.

```bash
python manage.py migrate
python manage.py seed_demo_data                          # fill every module; a second run changes nothing
python manage.py seed_demo_data --remove                 # take it all away again
python manage.py seed_demo_data --remove --with-linked   # also what was created since from these records
```

- It adds about 2,000 records over twelve months, marked `[Démo]`, `DEMO-` or `demo-`, with addresses in `example.invalid`. Existing rows are not changed.
- It sends no e-mail, webhook or new-client notice. The eleven `demo.*` accounts have no usable password, the API keys are revoked and the webhook endpoint is inactive.
- The table `erp_demorecord` lists each row created. `--remove` deletes these rows and their files, and nothing else. If later records depend on them, it lists these and stops. Audit log entries are kept.
- The pages an unused installation should leave empty stay empty: security events, sessions, permission changes.
- Never commit a filled `db.sqlite3`, and never copy it to the server.

## Results, 25 December 2026 (Python 3.14, SQLite)

| Suites | Tests | Result |
|---|---:|---|
| `tests.test_access`, `test_people`, `test_site`, `main` | 62 | passed |
| `apps/dashboard`, `tests.test_dashboard`, `test_reports` | 75 | passed |
| `apps/finance` `apps/projects` `apps/clients` `apps/startups` `apps/accounts` `apps/core` | 54 | passed |
| `apps/website` `apps/internships` `apps/services`, `tests.test_security`, `test_modules`, `test_api`, `test_accounting` | 110 | passed |
| `tests.test_hardening` (security review) | 18 | passed |
| `main.test_demo_erp` (demonstration data, 26 December) | 10 | passed |
| `tests.test_push` (push notifications, 26 December) | 18 | passed |
| **Total** | **347** | **passed** |

On MariaDB 10.11, 66 of them (accounting, modules, API, people, reports, finance) were run and passed.

Two existing tests were edited:

- `apps/internships/tests.py`: the initials moved to another HTML element.
- `apps/dashboard/test_date_and_legal_pages.py`: a project manager now gets 404 on a project they do not lead, so the test checks that, then makes them its manager.

## Checks on the running application

The figures below were taken before the demonstration records were removed. After that, and after the applications moved to `apps/`, all 301 tests and the crawl in production mode were run again without error.

| Check | Result |
|---|---|
| Production settings under Gunicorn: 587 addresses, as visitor and as staff | 585 pages, 2 redirects, no error |
| 47 CSS, JavaScript and image files, with fingerprinted names | all served |
| 130 menu pages at 390 px wide | six overflowed and were corrected; checked again |
| JavaScript errors | one, on the finance charts, corrected |
| Docker stack: web, worker, beat, MariaDB, Redis | started; task executed; backup made and restored |
| Nginx file | accepted by `nginx -t` |
| `manage.py check --deploy` | 2 warnings, explained in [SECURITY.md](SECURITY.md) |

## Not covered

Load, real mail delivery, real payment or partner services, browsers other than Chromium, screen readers, and an external penetration test.
