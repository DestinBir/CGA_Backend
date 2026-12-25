FROM python:3.14-slim
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 CGA_ENV_FILE=/dev/null DJANGO_SETTINGS_MODULE=main.settings.production
# Pango draws the PDF documents; mysqldump is used by "manage.py backup".
RUN apt-get update \
 && apt-get install -y --no-install-recommends libpango-1.0-0 libpangoft2-1.0-0 libharfbuzz-subset0 fonts-dejavu-core mariadb-client \
 && rm -rf /var/lib/apt/lists/* && useradd --create-home --uid 1000 cga
WORKDIR /srv/cga
COPY requirements/ requirements/
RUN pip install --no-cache-dir -r requirements/production.txt
COPY --chown=cga:cga . .
# The values below exist only during this step; the real ones come from the environment at start.
RUN DJANGO_SECRET_KEY=build-only-build-only-build-only-build-only-build-only DJANGO_ALLOWED_HOSTS=build python manage.py collectstatic --noinput \
 && mkdir -p media backups && chown cga:cga media backups
USER cga
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=40s CMD ["python", "-c", "import os,urllib.request as u; u.urlopen(u.Request('http://127.0.0.1:8000/health/', headers={'Host': os.environ['DJANGO_ALLOWED_HOSTS'].split(',')[0].lstrip('.')}), timeout=4)"]
CMD ["gunicorn", "-c", "deploy/gunicorn.conf.py", "-b", "0.0.0.0:8000", "main.wsgi:application"]
