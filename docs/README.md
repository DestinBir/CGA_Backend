# CGA Enterprise documentation

| Document | Use it to |
|---|---|
| [ARCHITECTURE.md](ARCHITECTURE.md) | understand how the application is built, and add a module |
| [MODULES.md](MODULES.md) | see what each of the 17 modules does and where it lives |
| [MODULE_SCREENS.md](MODULE_SCREENS.md) | find a back-office screen and its operations (generated) |
| [PERMISSION_MATRIX.md](PERMISSION_MATRIX.md) | see the default rights of each role (generated) |
| [DATABASE_SCHEMA.md](DATABASE_SCHEMA.md) | look up tables, columns and constraints (generated) |
| [API.md](API.md), [openapi.yaml](openapi.yaml) | connect a product or a partner |
| [DEPLOYMENT.md](DEPLOYMENT.md) | install, update, back up and restore |
| [MIGRATION_STRATEGY.md](MIGRATION_STRATEGY.md) | move existing data, including SQLite to MySQL, with the rehearsal report |
| [SECURITY.md](SECURITY.md) | review protections and open points |
| [TESTING.md](TESTING.md) | run the tests, and read the latest results |
| [KNOWN_LIMITATIONS.md](KNOWN_LIMITATIONS.md) | see what is missing, assumed, or waiting for a decision |
| [IMPLEMENTATION_PLAN.md](IMPLEMENTATION_PLAN.md), [PROGRESS.md](PROGRESS.md) | follow the work done and what remains |

Refresh the generated files after a change to models, screens or permissions: `python manage.py erp_docs`.
