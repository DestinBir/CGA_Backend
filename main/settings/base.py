import hashlib
import os
from pathlib import Path

from django.utils.csp import CSP

# Build paths inside the project like this: BASE_DIR / 'subdir'.
BASE_DIR = Path(__file__).resolve().parent.parent.parent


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


# CGA_ENV_FILE selects another file (rehearsals, containers); values in the file win over the shell.
load_env_file(Path(os.getenv('CGA_ENV_FILE') or BASE_DIR / '.env'))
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
# A script runs only from our own files or with this response's nonce. 'unsafe-eval' is what
# Alpine.js needs to read its x- attributes; styles are inline in many templates.
SECURE_CSP = {
    'default-src': [CSP.SELF],
    'script-src': [CSP.SELF, CSP.NONCE, CSP.UNSAFE_EVAL],
    'style-src': [CSP.SELF, CSP.UNSAFE_INLINE],
    'img-src': [CSP.SELF, 'data:', 'blob:', 'https:'],
    'font-src': [CSP.SELF, 'data:'],
    'connect-src': [CSP.SELF],
    'worker-src': [CSP.SELF],
    'object-src': [CSP.NONE],
    'base-uri': [CSP.SELF],
    'form-action': [CSP.SELF],
    'frame-ancestors': [CSP.NONE],
}

SECURITY_LOGIN_FAILURE_LIMIT = positive_env_int('SECURITY_LOGIN_FAILURE_LIMIT', '5')
SECURITY_LOGIN_WINDOW_SECONDS = positive_env_int('SECURITY_LOGIN_WINDOW_SECONDS', '900')
SECURITY_LOGIN_BLOCK_SECONDS = positive_env_int('SECURITY_LOGIN_BLOCK_SECONDS', '900')
# Failures on one account from any address. Higher than the limit above, so that a stranger
# cannot lock a colleague out with a handful of attempts.
SECURITY_ACCOUNT_FAILURE_LIMIT = positive_env_int('SECURITY_ACCOUNT_FAILURE_LIMIT', '20')
# Roles whose members must set up an authenticator app before using the back office.
TWO_FACTOR_REQUIRED_ROLES = env_list('TWO_FACTOR_REQUIRED_ROLES')

# Rate limits and API quotas are counted here. Without Redis each worker process counts alone.
CACHE_URL = os.getenv('CACHE_URL', '')
CACHES = {'default': {
    'BACKEND': 'django.core.cache.backends.redis.RedisCache', 'LOCATION': CACHE_URL, 'KEY_PREFIX': 'cga',
} if CACHE_URL else {'BACKEND': 'django.core.cache.backends.locmem.LocMemCache'}}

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
    'rest_framework',
    'drf_spectacular',
    'drf_spectacular_sidecar',
    # Core infrastructure (status, notifications, utils)
    'apps.core',
    
    # Main app (for custom template tags and management commands)
    'main',
    
    # CGA apps (Full-stack)
    'apps.accounts',
    'apps.website',
    'apps.services',
    'apps.clients',
    'apps.projects',
    'apps.finance',
    'apps.internships',
    'apps.dashboard',
    'apps.startups',

    # Enterprise modules
    'apps.access',
    'apps.erp',
    'apps.reporting',
    'apps.notifications',
    'apps.organization',
    'apps.hr',
    'apps.recruitment',
    'apps.accounting',
    'apps.work',
    'apps.products',
    'apps.subscriptions',
    'apps.crm',
    'apps.training',
    'apps.interns',
    'apps.communications',
    'apps.documents',
    'apps.integrations',
]

MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    'django.middleware.csp.ContentSecurityPolicyMiddleware',
    'apps.core.middleware.PrivatePagesMiddleware',
    'whitenoise.middleware.WhiteNoiseMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'apps.dashboard.security.SecurityMonitoringMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'apps.access.middleware.ActorMiddleware',
    'apps.accounts.middleware.MustChangePasswordMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
    'apps.dashboard.middleware.AutoMarkOverdueMiddleware',
    'apps.dashboard.middleware.TrackingMiddleware',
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
                'django.template.context_processors.csp',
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


def database_config():
    """SQLite by default; MySQL/MariaDB only when DB_ENGINE=mysql is explicit.

    DB_NAME/DB_USER may already be present in an .env prepared for a future
    switch, so their presence alone must never move the site to another database.
    """
    engine = os.getenv('DB_ENGINE', 'sqlite').strip().lower()
    if engine in {'mysql', 'mariadb'}:
        from main.mysql import use_available_driver

        use_available_driver()
        return {
            'ENGINE': 'django.db.backends.mysql',
            'NAME': os.getenv('DB_NAME', ''),
            'USER': os.getenv('DB_USER', ''),
            'PASSWORD': os.getenv('DB_PASSWORD', ''),
            'HOST': os.getenv('DB_HOST', '127.0.0.1'),
            'PORT': os.getenv('DB_PORT', '3306'),
            'CONN_MAX_AGE': int(os.getenv('DB_CONN_MAX_AGE', '60')),
            'CONN_HEALTH_CHECKS': True,
            'OPTIONS': {
                'charset': 'utf8mb4',
                'init_command': "SET sql_mode='STRICT_TRANS_TABLES', default_storage_engine=INNODB",
                'isolation_level': 'read committed',
            },
        }
    if engine != 'sqlite':
        raise ValueError("DB_ENGINE must be 'sqlite' or 'mysql'")
    return {
        'ENGINE': 'django.db.backends.sqlite3',
        'NAME': os.getenv('SQLITE_PATH') or BASE_DIR / 'db.sqlite3',
    }


DATABASES = {'default': database_config()}


# Password validation
# https://docs.djangoproject.com/en/6.0/ref/settings/#auth-password-validators

AUTH_PASSWORD_VALIDATORS = [
    {
        'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator',
        'OPTIONS': {'min_length': 10},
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
# STATICFILES_STORAGE was removed in Django 5.1; STORAGES is the supported setting.
STORAGES = {
    'default': {'BACKEND': 'django.core.files.storage.FileSystemStorage'},
    'staticfiles': {
        'BACKEND': (
            'django.contrib.staticfiles.storage.StaticFilesStorage' if DEBUG
            else 'main.storage.ForgivingManifestStaticFilesStorage'
        ),
    },
}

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

AUTHENTICATION_BACKENDS = [
    'django.contrib.auth.backends.ModelBackend',
    'apps.access.backends.ErpPermissionBackend',
]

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

# Alerts on phones and computers. No key: the feature is off and its screen says so.
WEBPUSH_PRIVATE_KEY = os.getenv('WEBPUSH_PRIVATE_KEY', '')
# The browsers' push services ask for a way to reach the sender: an https or mailto address.
WEBPUSH_CONTACT = os.getenv('WEBPUSH_CONTACT') or SITE_URL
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
        'apps.website': {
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

# ============================================================================
# API
# ============================================================================
REST_FRAMEWORK = {
    'DEFAULT_AUTHENTICATION_CLASSES': ['apps.integrations.auth.ApiKeyAuthentication'],
    'DEFAULT_PERMISSION_CLASSES': ['apps.integrations.auth.HasScope'],
    'DEFAULT_RENDERER_CLASSES': ['rest_framework.renderers.JSONRenderer'],
    'DEFAULT_PARSER_CLASSES': ['rest_framework.parsers.JSONParser'],
    'DEFAULT_THROTTLE_CLASSES': ['apps.integrations.auth.ClientThrottle'],
    'DEFAULT_PAGINATION_CLASS': 'apps.integrations.pagination.Pages',
    'DEFAULT_SCHEMA_CLASS': 'drf_spectacular.openapi.AutoSchema',
    'EXCEPTION_HANDLER': 'apps.integrations.api.handle_exception',
    'PAGE_SIZE': 50,
    'UNAUTHENTICATED_USER': None,
}
SPECTACULAR_SETTINGS = {
    'TITLE': 'CGA Enterprise API',
    'DESCRIPTION': 'Accès des produits et partenaires de Code, Growth Alive. En-tête requis : `Authorization: Api-Key <clé>`.',
    'VERSION': '1.0.0',
    'SERVE_INCLUDE_SCHEMA': False,
    'SWAGGER_UI_DIST': 'SIDECAR',
    'SWAGGER_UI_FAVICON_HREF': 'SIDECAR',
    'SCHEMA_PATH_PREFIX': r'/api/v1',
    'COMPONENT_SPLIT_REQUEST': True,
}

# Number of reverse proxies in front of the application that append to
# X-Forwarded-For. Leave at 0 unless requests always pass through them.
TRUSTED_PROXY_COUNT = int(os.getenv('TRUSTED_PROXY_COUNT', '0'))
