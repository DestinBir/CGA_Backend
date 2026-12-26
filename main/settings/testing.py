"""Automated tests: same application, cheaper password hashing, no network."""
import os
import tempfile

os.environ['DJANGO_DEBUG'] = 'True'

from .base import *  # noqa: E402,F401,F403

# Recommended by the Django docs: the production hasher is slow on purpose and
# dominated the suite's run time. No test asserts on the hash format.
PASSWORD_HASHERS = ['django.contrib.auth.hashers.MD5PasswordHasher']
EMAIL_BACKEND = 'django.core.mail.backends.locmem.EmailBackend'
CELERY_TASK_ALWAYS_EAGER = True
WEBPUSH_PRIVATE_KEY = ''       # tests that need a key make one

# Parallel workers clone the database to ``<name>_<n>.sqlite3``. A name per run
# lets several test commands run side by side without deleting each other's files.
if DATABASES['default']['ENGINE'].endswith('sqlite3'):  # noqa: F405
    _folder = '/dev/shm' if os.access('/dev/shm', os.W_OK) else tempfile.gettempdir()
    # Worker processes re-import this module: they must inherit the parent's name.
    _name = os.environ.setdefault('CGA_TEST_DATABASE', os.path.join(_folder, f'cga-tests-{os.getpid()}.sqlite3'))
    DATABASES['default']['TEST'] = {'NAME': _name}  # noqa: F405
