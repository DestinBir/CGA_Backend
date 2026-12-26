# Security

## In place

- **Permissions** are checked in views, services and the API. Hiding a button is never the protection. Nobody can hand out a right they do not hold.
- **Sign-in**: attempts limited per address (5 failures) and per account from any address (20 failures), two-factor codes with recovery codes, session list with remote sign-out, forced change of temporary passwords. `TWO_FACTOR_REQUIRED_ROLES` makes two-factor compulsory for chosen roles, including roles added next to the main one. Passwords have at least 10 characters.
- **Uploaded files** pass through Django. An upload folder that is not explicitly declared public is refused. Size and first bytes are checked against the extension.
- **Page content**: scripts run only from our own files or with a one-time nonce (Content-Security-Policy). HTML written by editors is cleaned with an allowlist when it is shown or sent. Do not add `onclick=` attributes or a `<script>` without `nonce="{{ csp_nonce }}"`: the browser will block them and a test will fail.
- **Secrets**: API keys are stored as fingerprints, two-factor secrets encrypted. Integration secrets stay in the environment; the screen shows only "configured" or "missing".
- **Audit**: changes, exports, refusals and permission changes are recorded, and the application refuses to edit or delete them.
- **Production settings**: HTTPS redirect, HSTS, secure cookies, no framing. The application does not start without a strong key.
- **Certificates**: public checks show an abbreviated name, unless the intern's profile is public. Revoked certificates say so.

`manage.py check --deploy` reports two warnings, both about extending HSTS to subdomains and browser preload lists. They are left off because they are hard to undo; turn them on once every subdomain uses HTTPS.

- **Push notifications**: messages are encrypted for the browser (RFC 8291), so the push service sees neither title nor text. Only the browsers' own push services can be called. A device is forgotten at sign-out, when all sessions are closed and when the account is suspended; a session that merely expires keeps it. Alerts for chat messages show the sender and subject, never the text. Other alerts show their title and first 240 characters, possibly on a locked screen.

## To do before opening to the public

1. **Lock the accounts that still use the first password.** Until December 2026 a migration created the team accounts with a password written in the code, so it is in the git history. On the local database, 4 of the 5 accounts still open with it. Run `python manage.py check_accounts` on the server, type that password when asked, then run it again with `--lock`. Before locking, make sure each person's e-mail address works: they will need the forgotten password link.
2. **Create an administrator.** The database has none: the highest role present is `direction`, which cannot manage roles, sessions or API keys. See [DEPLOYMENT.md](DEPLOYMENT.md#first-administrator).
3. **Stop the web server from serving `media/` directly.** On cPanel, Apache may serve that folder without asking Django. Test it: open the address of a CV while signed out. It must answer 404.
4. **Take the databases out of git.** `db.sqlite3` is versioned, and so was `db_1.sqlite3` until it moved to `archive/`. They contain personal data and password hashes. Follow the last section of [DEPLOIEMENT_MISE_A_JOUR.md](DEPLOIEMENT_MISE_A_JOUR.md). If the repository was ever shared, change every password.
5. **Set `CACHE_URL`.** Without Redis, each process counts sign-in attempts and API quotas alone.
6. **Set `TRUSTED_PROXY_COUNT`** to the real number of proxies, otherwise limits per address are wrong.
7. **Restrict the files on the server**: `chmod 600 .env db.sqlite3`.

## Decisions for CGA

- To find a visitor's country, a shortened address (network only, not the person's) is sent to `ip-api.com` over plain HTTP (`apps/dashboard/tracking.py`). Visits are counted until the visitor refuses. Decide whether the country is worth it, and whether to wait for consent.
- Public team pages show staff e-mail addresses and phone numbers.

## Review of 25 December 2026

Every address was called as a visitor, an intern and an employee; no page opened to someone who should not see it. Dependencies, uploads, sign-in, sessions, secrets, HTML output, exports, outgoing calls and server settings were read.

| Found | Fixed by |
|---|---|
| Team accounts created with a password written in the code | New installations get no usable password; `check_accounts` finds and locks the old ones |
| 11 known flaws in Django 6.1.2 | Django 6.1.4 |
| `pdfkit` can leak server files, no fix published | Removed; the other PDF generators remain |
| HTML of legal pages and newsletters shown as is: an editor could run code in a colleague's browser | Allowlist (`apps/core/utils/html.py`) |
| No Content-Security-Policy | Added, and every inline handler removed |
| A two-factor or webhook secret that cannot be decrypted was used as if valid | Treated as missing |
| Compulsory two-factor ignored added roles and private files | Both covered |
| No limit on guessing one account from many addresses | 20 failures per 15 minutes |
| The form limiter could be passed by sending requests at the same time | Atomic counter |
| Reset links used the address sent by the visitor's browser | `SITE_URL` in production |
| Certificate numbers follow each other, so names of former interns could be listed | Abbreviated name, 20 checks per 5 minutes, drafts hidden |
| Quote attachments accepted any file type; other uploads trusted the extension | Known formats only, content compared with the extension |
| Some addresses failed or revealed whether a record exists before sign-in | Sign-in is checked first |
| Someone made to change their password could not sign out | Fixed |

The tests are in `tests/test_hardening.py`.

**Remaining:** Pillow 13.0.0 has one published flaw (CVE-2026-137940, a crash in `ImageMath`) without a fixed version. The application does not use `ImageMath`. Alpine.js needs `'unsafe-eval'` in the policy.
