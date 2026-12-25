# Progress

State on 25 December 2026, branch `platform-unification-2026`. Nothing is committed or deployed.

## Done

All modules A to Q ([inventory](MODULES.md)), the public site, data tools, deployment files, 301 passing tests, and the migration of the local database with no original value changed.

## Remaining, in order

1. Review and commit. **Do not commit `db.sqlite3`**: a `git pull` on the server would overwrite the live database.
2. Create the administrator account and turn on two-factor.
3. Provide the [external settings](DEPLOYMENT.md#external-settings-still-to-provide).
4. Rehearse the update on a copy of the production database, then update production.
5. Go through the [security list](SECURITY.md#to-do-before-opening-to-the-public).
6. Have the accounts validated. Check production for "[Démo]" records.
