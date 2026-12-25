# Data migration

Principle: original tables keep their rows, the ERP adds its own tables beside them, and every step is compared with a record made before it.

| Command | Role |
|---|---|
| `manage.py backup FOLDER` | Archive database and uploads, with an integrity check |
| `manage.py verify_data --save FILE`, `--compare FILE` | Record row counts and totals of every table, then report any loss |
| `manage.py adopt_legacy [--dry-run]` | Create leads, consents, candidacies, products and ledger entries for existing records. Safe to repeat. |
| `manage.py sync_ledger --check` | Compare every invoice, payment and expense with the ledger |
| `manage.py copy_to_mysql SOURCE --replace-setup-rows` | Copy a migrated SQLite file into a new MySQL or MariaDB database |

## Update an existing database

```bash
python manage.py backup ~/backups
python manage.py verify_data --save ~/backups/before.json
python manage.py migrate
python manage.py adopt_legacy --dry-run      # read it, then run it without --dry-run
python manage.py adopt_legacy
python manage.py verify_data --compare ~/backups/before.json     # "Nothing was lost or altered."
python manage.py sync_ledger --check
```

To go back, restore the backup and the previous code. Do not rely on reverse migrations.

## Move from SQLite to MySQL or MariaDB

1. Stop the site and the Celery processes, so nothing is written during the copy.
2. Update the SQLite database as above.
3. Create an **empty** `utf8mb4` database and set the `DB_*` variables with `DB_ENGINE=mysql`.
4. Run `python manage.py migrate`, then `python manage.py copy_to_mysql /path/to/db.sqlite3 --replace-setup-rows`.
5. Run `verify_data --compare` and `sync_ledger --check`, then start the site.

The copy runs in one transaction and is undone unless every table has the same rows and totals. It refuses a target that already contains clients, projects, invoices, payments, expenses, ledger entries, contacts, quotes, applications or unknown users. The SQLite file is only read.

MariaDB does not support conditional unique constraints (warning `models.W036`). The rule concerned, one active invoice per subscription period, is kept by a lock in `apps/subscriptions/services.py`.

## Report, 25 December 2026

| Step | Result |
|---|---|
| Rehearsal on a copy of `db.sqlite3` | 27 migrations, nothing lost |
| Local `db.sqlite3` | Migrated. Every value of every original row was compared with the backup: no difference. |
| Records adopted | 20 leads, 3 products, 34 ledger entries. No candidacy: the 16 applications are for internships. |
| Second run of `adopt_legacy` (on the copy) | 0 created |
| Copy to MariaDB 10.11 (test container) | Same rows and totals, 230 pages opened, 66 business tests passed |
| **Production** | **Not touched** |

The backup made just before is in `../CGA_Backend_backups/avant-migration-20261225-202240/`.

The demonstration records, which included the adopted leads and all 34 ledger entries, were then deleted from the local database at CGA's request. The backup made before that is in `../CGA_Backend_backups/avant-nettoyage-20261225-213814/`.
