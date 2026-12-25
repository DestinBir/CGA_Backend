"""Production: refuses to start when a security-critical value is missing."""
import os

from django.core.exceptions import ImproperlyConfigured  # noqa: E402

from .base import *  # noqa: E402,F401,F403
from .base import env_bool  # noqa: E402

if len(os.getenv('DJANGO_SECRET_KEY', '')) < 50:
    raise ImproperlyConfigured('DJANGO_SECRET_KEY must be set to a random value of at least 50 characters.')
if not os.getenv('DJANGO_ALLOWED_HOSTS'):
    raise ImproperlyConfigured('DJANGO_ALLOWED_HOSTS must be set.')

# base.py was already loaded, possibly in debug mode, by the time this file runs (importing
# main.settings.production imports main.settings first). What depends on DEBUG is set again here.
DEBUG = False
SECURE_PROXY_SSL_HEADER = ('HTTP_X_FORWARDED_PROTO', 'https')
STORAGES = {**STORAGES, 'staticfiles': {'BACKEND': 'main.storage.ForgivingManifestStaticFilesStorage'}}  # noqa: F405
SECURE_SSL_REDIRECT = env_bool('DJANGO_SECURE_SSL_REDIRECT', True)
SECURE_REDIRECT_EXEMPT = [r'^health/$']       # probed over plain HTTP inside the server
SECURE_HSTS_SECONDS = int(os.getenv('DJANGO_SECURE_HSTS_SECONDS', '3600'))
SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True
SECURE_REFERRER_POLICY = 'same-origin'
CELERY_TASK_ALWAYS_EAGER = env_bool('CELERY_TASK_ALWAYS_EAGER', False)
