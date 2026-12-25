# Security

## In place

- **Permissions** are checked in views, services and the API. Hiding a button is never the protection. Nobody can hand out a right they do not hold.
- **Sign-in**: attempts limited per account and address, two-factor codes with recovery codes, session list with remote sign-out, forced change of temporary passwords. `TWO_FACTOR_REQUIRED_ROLES` makes two-factor compulsory for chosen roles.
- **Uploaded files** pass through Django. An upload folder that is not explicitly declared public is refused. Size and first bytes are checked against the extension.
- **Secrets**: API keys are stored as fingerprints, two-factor secrets encrypted. Integration secrets stay in the environment; the screen shows only "configured" or "missing".
- **Audit**: changes, exports, refusals and permission changes are recorded, and the application refuses to edit or delete them.
- **Production settings**: HTTPS redirect, HSTS, secure cookies, no framing. The application does not start without a strong key.
- **Certificates**: the training check shows an abbreviated name. Revoked certificates say so.

`manage.py check --deploy` reports two warnings, both about extending HSTS to subdomains and browser preload lists. They are left off because they are hard to undo; turn them on once every subdomain uses HTTPS.

## To do before opening to the public

1. **Create an administrator.** The database has none: the highest role present is `direction`, which cannot manage roles, sessions or API keys. See [DEPLOYMENT.md](DEPLOYMENT.md#first-administrator).
2. **Stop the web server from serving `media/` directly.** On cPanel, Apache may serve that folder without asking Django. Test it: open the address of a CV while signed out. It must answer 404.
3. **Take the databases out of git.** `db.sqlite3` is versioned, and so was `db_1.sqlite3` until it moved to `archive/`. They contain personal data and password hashes. Follow the last section of [DEPLOIEMENT_MISE_A_JOUR.md](DEPLOIEMENT_MISE_A_JOUR.md). If the repository was ever shared, change every password.
4. **Set `CACHE_URL`.** Without Redis, each process counts sign-in attempts and API quotas alone.
5. **Set `TRUSTED_PROXY_COUNT`** to the real number of proxies, otherwise limits per address are wrong.

## Decisions for CGA

- Visitor addresses are sent to `ip-api.com` over plain HTTP to find the country (`apps/dashboard/tracking.py`). Visits are counted until the visitor refuses. Decide whether the country is worth it, and whether to wait for consent.
- Public team pages show staff e-mail addresses and phone numbers.
- The internship certificate page shows the full name of the holder.
