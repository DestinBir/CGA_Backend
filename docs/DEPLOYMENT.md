# Deployment

Nothing has been deployed. Choose one of three ways: **A** cPanel (today's hosting), **B** a server of your own, **C** Docker. All three start with `.env`: copy `.env.example`, which explains each variable.

## A. cPanel with Passenger

```bash
cd ~/CGA_Backend && source <venv>/bin/activate
python manage.py backup ~/backups            # first update: use the sqlite3 command in docs/DEPLOIEMENT_MISE_A_JOUR.md
cp db.sqlite3 ~/backups/db-live.sqlite3
git pull                                     # git replaces db.sqlite3 by the repository's copy
cp ~/backups/db-live.sqlite3 db.sqlite3      # put the live database back, always
pip install -r requirements.txt
```

Then update the data as in [MIGRATION_STRATEGY.md](MIGRATION_STRATEGY.md), and finish:

```bash
python manage.py collectstatic --noinput
touch tmp/restart.txt
```

Set `DJANGO_SETTINGS_MODULE=main.settings.production` in the cPanel application, not only in `.env`: it is read before that file. Background tasks: see `deploy/celery_setup.sh`; they need Redis. Python 3.12 or later is required by Django 6; the tests ran on 3.14.

## B. Ubuntu or Debian server

```bash
sudo apt install python3-venv nginx mariadb-server redis-server mariadb-client libpango-1.0-0 libpangoft2-1.0-0 libharfbuzz-subset0
sudo useradd --system --home /srv/cga cga            # then place the code in /srv/cga
python3 -m venv env && env/bin/pip install -r requirements/production.txt
env/bin/python manage.py migrate && env/bin/python manage.py collectstatic --noinput
sudo cp deploy/systemd/cga-*.service /etc/systemd/system/
sudo cp deploy/nginx/cga.conf /etc/nginx/sites-available/cga      # adapt the domain, enable the site, obtain the certificate
sudo systemctl enable --now cga-web cga-worker cga-beat
```

`TRUSTED_PROXY_COUNT=1` with this Nginx file.

## C. Docker

```bash
docker compose up -d --build
docker compose exec web python manage.py migrate
```

Port 8000 listens on the machine only. Put Nginx with HTTPS in front.

## First administrator

```bash
python manage.py createsuperuser
```

Sign in, open **Ma sécurité**, turn on two-factor, then give each person their role in **Comptes et droits**. The team accounts created by the migrations must change their password at first sign-in.

## Health

`GET /health/` answers 200 with `{"status": "ok", "database": "ok", "cache": "ok"}`, or 503 naming what is down. Point your monitoring at it.

## Backups

```bash
15 2 * * *  cd /srv/cga && env/bin/python manage.py backup /srv/backups --keep 14
```

Copy the folder to another machine: a backup on the same disk does not survive the disk. Restore:

```bash
gunzip -c db-DATE.sqlite3.gz > db.sqlite3            # SQLite, site stopped
gunzip -c db-DATE.sql.gz | mysql -u USER -p DATABASE   # MySQL or MariaDB
tar xzf media-DATE.tar.gz                            # recreates media/
```

Keep `DJANGO_SECRET_KEY` safe as well: without it, stored two-factor secrets cannot be read.

## Push notifications

Alerts on phones and computers, even when the site is closed. Each person switches them on under Notifications > Préférences.

1. On the server, run once: `python manage.py push_keys --write`. It adds `WEBPUSH_PRIVATE_KEY` to `.env`. Each installation has its own key; keep it in your backups, because a new key obliges everyone to switch their devices on again.
2. Restart the application and the Celery workers.
3. The site must use HTTPS (`localhost` also works), and the server must be able to reach Google, Mozilla, Microsoft and Apple on port 443.

On iPhone and iPad (iOS 16.4 or later), the person first adds the site to the home screen and opens it from there. Without a key the feature is off and its screen says so. With `CELERY_TASK_ALWAYS_EAGER=True`, alerts are sent inside the web request and are not retried.

## After each update

1. `/health/` answers 200, and the home page, sign-in and dashboard open.
2. `manage.py sync_ledger --check` finds no difference.
3. A private file address answers 404 when signed out.

## External settings still to provide

| Service | Needed | Without it |
|---|---|---|
| SMTP | `EMAIL_*`, `INFO_EMAIL_*`, `NEWSLETTER_EMAIL_*`, plus SPF, DKIM and DMARC records | Messages go to the log, nobody receives them |
| Redis | `CELERY_BROKER_URL`, `CACHE_URL` | No scheduled task; limits counted per process |
| MySQL or MariaDB | `DB_ENGINE=mysql`, `DB_*` | SQLite, suited to a few simultaneous users |
| HTTPS certificate | Let's Encrypt or the host | The production settings redirect to HTTPS, so the site is unreachable |
| B-Shule, ATLAS, KANSI, payment providers | Their address and secret, declared in **API et intégrations** | Status "Manquant" |
