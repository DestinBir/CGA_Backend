import hashlib
import os
from pathlib import Path

# Build paths inside the project like this: BASE_DIR / 'subdir'.
BASE_DIR = Path(__file__).resolve().parent.parent


def load_env_file(path):
    """Load KEY=VALUE pairs from a local .env file without extra dependencies."""
    if not path.exists():
        return

    for raw_line in path.read_text(encoding='utf-8').splitlines():
        line = raw_line.strip()
        if not line or line.startswith('#') or '=' not in line:
            continue

        key, value = line.split('=', 1)
        key = key.strip()
        value = value.strip()

        if (
            len(value) >= 2 and
            ((value[0] == '"' and value[-1] == '"') or (value[0] == "'" and value[-1] == "'"))
        ):
            value = value[1:-1]

        if value:
            os.environ[key] = value
        else:
            os.environ.setdefault(key, value)


load_env_file(BASE_DIR / '.env')
SITE_URL = os.getenv('SITE_URL', 'https://codegrowthalive.com').rstrip('/')

def env_bool(name, default=False):
    return os.getenv(name, str(default)).strip().lower() in {'1', 'true', 'yes', 'on'}


def env_list(name, default=''):
    return [item.strip() for item in os.getenv(name, default).split(',') if item.strip()]


def positive_env_int(name, default):
    value = int(os.getenv(name, default))
    if value < 1:
        raise ValueError(f'{name} must be a positive integer')
    return value


SECRET_KEY = os.getenv('DJANGO_SECRET_KEY') or hashlib.sha256(
    f'local-development:{BASE_DIR}'.encode()
).hexdigest()

# Warn when using the insecure fallback key in production
if not os.getenv('DJANGO_SECRET_KEY'):
    import sys
    try:
        print(
            'WARNING: DJANGO_SECRET_KEY is not set. '
            'Using a deterministic fallback key derived from BASE_DIR. '
            'This is INSECURE in production. Set DJANGO_SECRET_KEY in your environment.',
            file=sys.stderr,
        )
    except (OSError, ValueError):
        # WSGI servers such as Passenger may expose a stderr without a file
        # descriptor, which makes print() raise io.UnsupportedOperation.
        pass

# Local environment defaults.
# For production, set DJANGO_DEBUG=False, DJANGO_ALLOWED_HOSTS and DJANGO_SECRET_KEY
# in the environment, then uncomment/adapt the production security block below.
DEBUG = env_bool('DJANGO_DEBUG', True)

# The leading dot matches the apex domain and every subdomain
# (dashboard., mail.dashboard., www., ...).
ALLOWED_HOSTS = env_list('DJANGO_ALLOWED_HOSTS', 'localhost,127.0.0.1,.codegrowthalive.com')
CSRF_TRUSTED_ORIGINS = env_list(
    'DJANGO_CSRF_TRUSTED_ORIGINS',
    'https://codegrowthalive.com,https://*.codegrowthalive.com,'
    'http://localhost:8000,http://127.0.0.1:8000',
)
SECURE_SSL_REDIRECT = env_bool('DJANGO_SECURE_SSL_REDIRECT', False)
SECURE_HSTS_SECONDS = int(os.getenv('DJANGO_SECURE_HSTS_SECONDS', '0'))
SECURE_HSTS_INCLUDE_SUBDOMAINS = env_bool('DJANGO_SECURE_HSTS_INCLUDE_SUBDOMAINS', False)
SECURE_HSTS_PRELOAD = env_bool('DJANGO_SECURE_HSTS_PRELOAD', False)
SESSION_COOKIE_SECURE = env_bool('DJANGO_SESSION_COOKIE_SECURE', False)
CSRF_COOKIE_SECURE = env_bool('DJANGO_CSRF_COOKIE_SECURE', False)
SESSION_COOKIE_HTTPONLY = True
SECURE_CONTENT_TYPE_NOSNIFF = True
X_FRAME_OPTIONS = 'DENY'

SECURITY_LOGIN_FAILURE_LIMIT = positive_env_int('SECURITY_LOGIN_FAILURE_LIMIT', '5')
SECURITY_LOGIN_WINDOW_SECONDS = positive_env_int('SECURITY_LOGIN_WINDOW_SECONDS', '900')
SECURITY_LOGIN_BLOCK_SECONDS = positive_env_int('SECURITY_LOGIN_BLOCK_SECONDS', '900')

if not DEBUG:
    SECURE_PROXY_SSL_HEADER = ('HTTP_X_FORWARDED_PROTO', 'https')

# Application definition

INSTALLED_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    'django.contrib.sitemaps',
    'django.contrib.humanize',
    # Core infrastructure (status, notifications, utils)
    'core',
    
    # Main app (for custom template tags and management commands)
    'main',
    
    # CGA apps (Full-stack)
    'accounts',
    'website',
    'services',
    'clients',
    'projects',
    'finance',
    'internships',
    'dashboard',
]

MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    'whitenoise.middleware.WhiteNoiseMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'dashboard.security.SecurityMonitoringMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'accounts.middleware.MustChangePasswordMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
    'dashboard.middleware.AutoMarkOverdueMiddleware',
    'dashboard.middleware.TrackingMiddleware',
]


ROOT_URLCONF = 'main.urls'

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [BASE_DIR / 'templates'],
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.debug',
                'django.template.context_processors.request',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
                'django.template.context_processors.media',
                'django.template.context_processors.static',
                'main.context_processors.global_context',  # Custom context
            ],
        },
    },
]

WSGI_APPLICATION = 'main.wsgi.application'


DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.sqlite3',
        'NAME': BASE_DIR / 'db.sqlite3',
    }
}

# Production MySQL configuration (uncomment when switching to MySQL)
# 


# Password validation
# https://docs.djangoproject.com/en/6.0/ref/settings/#auth-password-validators

AUTH_PASSWORD_VALIDATORS = [
    {
        'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator',
    },
]


# Internationalization

LANGUAGE_CODE = 'fr'
TIME_ZONE = 'Africa/Lubumbashi'
USE_TZ = True


# Static files (CSS, JavaScript, Images)
# https://docs.djangoproject.com/en/6.0/howto/static-files/

STATIC_URL = '/static/'
STATIC_ROOT = BASE_DIR / 'staticfiles'
STATICFILES_DIRS = [
    BASE_DIR / 'static',
]
if not DEBUG:
    STATICFILES_STORAGE = 'whitenoise.storage.CompressedManifestStaticFilesStorage'

# Media files
MEDIA_URL = '/media/'
MEDIA_ROOT = BASE_DIR / 'media'

# Default primary key field type
DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'

# ========================
# CELERY
# ========================

CELERY_BROKER_URL = os.getenv('CELERY_BROKER_URL', 'redis://127.0.0.1:6379/0')
CELERY_RESULT_BACKEND = os.getenv('CELERY_RESULT_BACKEND', 'redis://127.0.0.1:6379/0')
CELERY_TIMEZONE = TIME_ZONE
CELERY_ENABLE_UTC = True
CELERY_TASK_SERIALIZER = 'json'
CELERY_RESULT_SERIALIZER = 'json'
CELERY_ACCEPT_CONTENT = ['json']
CELERY_TASK_IGNORE_RESULT = True
# Run tasks synchronously in local development so emails work without Redis.
CELERY_TASK_ALWAYS_EAGER = env_bool('CELERY_TASK_ALWAYS_EAGER', DEBUG)
CELERY_TASK_EAGER_PROPAGATES = True


# Custom User Model
AUTH_USER_MODEL = 'accounts.User'

# Login URLs
LOGIN_URL = '/accounts/login/'
LOGIN_REDIRECT_URL = '/dashboard/'
LOGOUT_REDIRECT_URL = '/'


# ========================
# EMAIL CONFIGURATION
# ========================

EMAIL_HOST = os.getenv('EMAIL_HOST', 's1027.use1.mysecurecloudhost.com')
EMAIL_PORT = int(os.getenv('EMAIL_PORT', '465'))
EMAIL_HOST_USER = os.getenv('EMAIL_HOST_USER', 'newsletter@codegrowthalive.com')
EMAIL_HOST_PASSWORD = os.getenv('EMAIL_HOST_PASSWORD', '')
INFO_EMAIL_HOST_USER = os.getenv('INFO_EMAIL_HOST_USER', EMAIL_HOST_USER)
INFO_EMAIL_HOST_PASSWORD = os.getenv('INFO_EMAIL_HOST_PASSWORD', EMAIL_HOST_PASSWORD)
NEWSLETTER_EMAIL_HOST_USER = os.getenv('NEWSLETTER_EMAIL_HOST_USER', EMAIL_HOST_USER)
NEWSLETTER_EMAIL_HOST_PASSWORD = os.getenv('NEWSLETTER_EMAIL_HOST_PASSWORD', EMAIL_HOST_PASSWORD)
EMAIL_USE_TLS = env_bool('EMAIL_USE_TLS', False)
EMAIL_USE_SSL = env_bool('EMAIL_USE_SSL', True)
EMAIL_TIMEOUT = int(os.getenv('EMAIL_TIMEOUT', '20'))
# Local default: console backend unless at least one SMTP password is provided.
_EMAIL_HAS_CREDENTIALS = bool(
    EMAIL_HOST_PASSWORD or INFO_EMAIL_HOST_PASSWORD or NEWSLETTER_EMAIL_HOST_PASSWORD
)
EMAIL_BACKEND = (
    'django.core.mail.backends.smtp.EmailBackend'
    if _EMAIL_HAS_CREDENTIALS else
    'django.core.mail.backends.console.EmailBackend'
)
DEFAULT_FROM_EMAIL = os.getenv('DEFAULT_FROM_EMAIL', 'info@codegrowthalive.com')
SERVER_EMAIL = os.getenv('SERVER_EMAIL', 'info@codegrowthalive.com')

# Email recipients for notifications
INFO_EMAIL = os.getenv('INFO_EMAIL', 'info@codegrowthalive.com')
NEWSLETTER_EMAIL = os.getenv('NEWSLETTER_EMAIL', 'newsletter@codegrowthalive.com')

# Dashboard URL (used in email notifications and redirects)
# For emails sent outside request context, this provides a fallback
DASHBOARD_URL = os.getenv('DASHBOARD_URL', 'http://localhost:8000/dashboard/')

# ========================
# LOGGING
# ========================

LOGGING = {
    'version': 1,
    'disable_existing_loggers': False,
    'formatters': {
        'verbose': {
            'format': '{levelname} {asctime} {module} {message}',
            'style': '{',
        },
    },
    'handlers': {
        'console': {
            'class': 'logging.StreamHandler',
            'formatter': 'verbose',
        },
    },
    'loggers': {
        'django': {
            'handlers': ['console'],
            'level': os.getenv('DJANGO_LOG_LEVEL', 'INFO'),
            'propagate': False,
        },
        'website': {
            'handlers': ['console'],
            'level': 'WARNING',
            'propagate': False,
        },
    },
    'root': {
        'handlers': ['console'],
        'level': os.getenv('DJANGO_LOG_LEVEL', 'INFO'),
    },
}
