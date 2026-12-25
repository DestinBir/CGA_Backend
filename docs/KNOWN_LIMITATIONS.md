# Known limitations

## Needs a decision or a specialist

- **Chart of accounts and statements.** Accounts follow the OHADA numbering, but an accountant must validate the plan and the postings before official use. Equipment expenses go to account 244, payments without a known counterpart to 471.
- **Payroll.** Social contributions and income tax rates are not filled in. The system will not guess legal rates.
- **Double counting of salaries.** The expense category "salary" still exists beside payroll. Use one or the other.
- **Demonstration records.** Removed from the local database on 25 December 2026. Look for "[Démo]" records in production too: they would count in every figure.
- **Claims on the public site.** The default page description announces "more than 500 satisfied clients", a text that predates this work. Check that it is true.
- **Changed default rights.** Project managers reach only projects they lead or take part in, and employees see only their own records.

## Technical

- **SQLite** accepts one writer at a time. Move to MySQL or MariaDB before several people work together.
- **MariaDB** does not enforce the conditional unique constraint on subscription invoices; the code does.
- **Newsletters** record sending, bounces and unsubscriptions. Opens and clicks are not tracked.
- **Payments** are recorded by hand. No payment provider is connected.
- **Two-factor** uses authenticator apps. There are no passkeys or SMS codes.
- **Interface language** is French only.
- **Backups** are kept on the same server unless you copy them elsewhere, and they are not encrypted.
- **Files served by Django** suit the current volume. A large library of files would need Nginx `X-Accel-Redirect` or object storage.
- **Unused files** kept on purpose: see "Replaced or removed" in [MODULES.md](MODULES.md).
