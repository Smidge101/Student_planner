"""StudyWebPlanner settings.

Everything that differs between your laptop and production comes from
environment variables: backend/.env locally, the Render dashboard in production.
"""

import os
import re
import sys
from pathlib import Path
from urllib.parse import unquote, urlparse

from dotenv import load_dotenv

# Build paths inside the project like this: BASE_DIR / 'subdir'.
BASE_DIR = Path(__file__).resolve().parent.parent
# The built React app (npm run build) that Django serves in production.
FRONTEND_DIST = BASE_DIR.parent / 'frontend' / 'dist'

# Load variables from backend/.env (never committed; see .env.example).
load_dotenv(BASE_DIR / '.env')


SECRET_KEY = os.environ['DJANGO_SECRET_KEY']

DEBUG = os.environ.get('DJANGO_DEBUG', 'False') == 'True'

ALLOWED_HOSTS = [h for h in os.environ.get('DJANGO_ALLOWED_HOSTS', '').split(',') if h]
CSRF_TRUSTED_ORIGINS = [o for o in os.environ.get('DJANGO_CSRF_TRUSTED_ORIGINS', '').split(',') if o]

# Render sets this to the app's public address, e.g. studywebplanner.onrender.com.
RENDER_EXTERNAL_HOSTNAME = os.environ.get('RENDER_EXTERNAL_HOSTNAME')
if RENDER_EXTERNAL_HOSTNAME:
    ALLOWED_HOSTS.append(RENDER_EXTERNAL_HOSTNAME)
    CSRF_TRUSTED_ORIGINS.append(f'https://{RENDER_EXTERNAL_HOSTNAME}')


# Application definition

INSTALLED_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',

    # Third-party apps
    'rest_framework',
    'corsheaders',
    
    # Local apps
    'core',
    'planner',
]

MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    # Serves the admin's CSS and the built React app's files efficiently.
    'whitenoise.middleware.WhiteNoiseMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'corsheaders.middleware.CorsMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
]

ROOT_URLCONF = 'config.urls'

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [],
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.request',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
            ],
        },
    },
]

WSGI_APPLICATION = 'config.wsgi.application'


# Database
# https://docs.djangoproject.com/en/5.2/ref/settings/#databases

def _database_from_url(url):
    """postgresql://user:password@host:port/name -> Django settings.
    Render provides DATABASE_URL in this form."""
    parts = urlparse(url)
    return {
        'ENGINE': 'django.db.backends.postgresql',
        'NAME': unquote(parts.path.lstrip('/')),
        'USER': unquote(parts.username or ''),
        'PASSWORD': unquote(parts.password or ''),
        'HOST': parts.hostname or '',
        'PORT': str(parts.port or 5432),
        'CONN_MAX_AGE': 600,
        'CONN_HEALTH_CHECKS': True,
    }


if os.environ.get('DATABASE_URL'):
    DATABASES = {'default': _database_from_url(os.environ['DATABASE_URL'])}
else:  # local development: the DB_* values in backend/.env
    DATABASES = {
        'default': {
            'ENGINE': 'django.db.backends.postgresql',
            'NAME': os.environ.get('DB_NAME', 'studywebplanner'),
            'USER': os.environ.get('DB_USER', 'postgres'),
            'PASSWORD': os.environ.get('DB_PASSWORD', ''),
            'HOST': os.environ.get('DB_HOST', 'localhost'),
            'PORT': os.environ.get('DB_PORT', '5432'),
        }
    }


# Password validation
# https://docs.djangoproject.com/en/5.2/ref/settings/#auth-password-validators

AUTH_PASSWORD_VALIDATORS = [
    {
        'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator',
        'OPTIONS': {'user_attributes': ('username', 'full_name', 'email')},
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
# https://docs.djangoproject.com/en/5.2/topics/i18n/

LANGUAGE_CODE = 'en-us'

TIME_ZONE = 'UTC'

USE_I18N = True

USE_TZ = True


# Static files (CSS, JavaScript, Images)
# https://docs.djangoproject.com/en/5.2/howto/static-files/

STATIC_URL = 'static/'
STATIC_ROOT = BASE_DIR / 'staticfiles'  # filled by `collectstatic` during the build
STORAGES = {
    'default': {'BACKEND': 'django.core.files.storage.FileSystemStorage'},
    'staticfiles': {
        'BACKEND': (
            'django.contrib.staticfiles.storage.StaticFilesStorage' if DEBUG
            else 'whitenoise.storage.CompressedManifestStaticFilesStorage'
        ),
    },
}
# The React build's files (/assets/..., the favicon) are served from the site root.
WHITENOISE_ROOT = FRONTEND_DIST if FRONTEND_DIST.exists() else None


def WHITENOISE_IMMUTABLE_FILE_TEST(path, url):
    """Files whose names contain a content hash can be cached forever: Vite's
    /assets/ files and collectstatic's admin files (e.g. base.96c479cedf7a.css)."""
    return url.lstrip('/').startswith('assets/') or bool(re.match(r'^.+\.[0-9a-f]{12}\..+$', url))


# Default primary key field type
# https://docs.djangoproject.com/en/5.2/ref/settings/#default-auto-field

DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'

# Custom user model. Set before the first migration; hard to change later.
AUTH_USER_MODEL = 'core.User'

# Allow the React frontend to communicate with Django
CORS_ALLOWED_ORIGINS = [
    "http://localhost:5173",
    "http://127.0.0.1:5173",
]

# API defaults: logged-in session required everywhere unless a view opts out.
REST_FRAMEWORK = {
    'DEFAULT_AUTHENTICATION_CLASSES': [
        'rest_framework.authentication.SessionAuthentication',
    ],
    'DEFAULT_PERMISSION_CLASSES': [
        'rest_framework.permissions.IsAuthenticated',
    ],
    'DEFAULT_THROTTLE_RATES': {
        # Login and signup attempts per client IP.
        'auth': '10/min',
        # "Try the demo" accounts per IP.
        'demo': '10/hour',
        # Welcome-page contact form messages per IP.
        'contact': '3/hour',
        # Help page bug reports per user.
        'reports': '5/hour',
    },
}

# Sessions last two weeks; the React app reads the CSRF cookie to send it back.
SESSION_COOKIE_AGE = 60 * 60 * 24 * 14
CSRF_COOKIE_HTTPONLY = False

# True while `manage.py test` runs (see the test overrides at the end).
TESTING = len(sys.argv) > 1 and sys.argv[1] == 'test'


# ---------- Email ----------
# Development: no EMAIL_HOST, so emails are printed in the runserver terminal.
# Production (e.g. Resend): EMAIL_HOST=smtp.resend.com, EMAIL_PORT=587,
# EMAIL_HOST_USER=resend, EMAIL_HOST_PASSWORD=<API key>.
EMAIL_HOST = os.environ.get('EMAIL_HOST', '')
if EMAIL_HOST:
    EMAIL_BACKEND = 'django.core.mail.backends.smtp.EmailBackend'
    EMAIL_PORT = int(os.environ.get('EMAIL_PORT', '587'))
    EMAIL_HOST_USER = os.environ.get('EMAIL_HOST_USER', '')
    EMAIL_HOST_PASSWORD = os.environ.get('EMAIL_HOST_PASSWORD', '')
    EMAIL_USE_TLS = True
    EMAIL_TIMEOUT = 10
else:
    EMAIL_BACKEND = 'django.core.mail.backends.console.EmailBackend'
    # Windows terminals default to a legacy encoding; printing an email with
    # "→" or "María" would crash. UTF-8 output makes dev printing safe.
    if hasattr(sys.stdout, 'reconfigure'):
        sys.stdout.reconfigure(encoding='utf-8', errors='replace')
DEFAULT_FROM_EMAIL = os.environ.get('DEFAULT_FROM_EMAIL', 'StudyWebPlanner <noreply@localhost>')

# Where links in emails point (the React app) and where the admin lives.
FRONTEND_URL = os.environ.get('FRONTEND_URL', 'http://localhost:5173')
BACKEND_URL = os.environ.get('BACKEND_URL', 'http://127.0.0.1:8000')

# Help-page reports are emailed here. Empty = only saved in the admin.
REPORTS_EMAIL = os.environ.get('REPORTS_EMAIL', '')

# Password reset links expire after an hour.
PASSWORD_RESET_TIMEOUT = 60 * 60

# ---------- Production hardening (anything not running with DEBUG=True) ----------
if not DEBUG:
    # Render terminates HTTPS and tells Django the original scheme in this header.
    SECURE_PROXY_SSL_HEADER = ('HTTP_X_FORWARDED_PROTO', 'https')
    SECURE_SSL_REDIRECT = os.environ.get('DJANGO_SECURE_SSL_REDIRECT', 'True') == 'True'
    SESSION_COOKIE_SECURE = SECURE_SSL_REDIRECT
    CSRF_COOKIE_SECURE = SECURE_SSL_REDIRECT
    # Start HSTS at an hour; raise it once the site has run fine on HTTPS for a while.
    SECURE_HSTS_SECONDS = int(os.environ.get('DJANGO_HSTS_SECONDS', '3600'))
    # Throttling (login/signup limits) must be shared by all server workers.
    CACHES = {'default': {'BACKEND': 'django.core.cache.backends.db.DatabaseCache', 'LOCATION': 'django_cache'}}
    if RENDER_EXTERNAL_HOSTNAME:
        FRONTEND_URL = os.environ.get('FRONTEND_URL', f'https://{RENDER_EXTERNAL_HOSTNAME}')
        BACKEND_URL = os.environ.get('BACKEND_URL', f'https://{RENDER_EXTERNAL_HOSTNAME}')

# ---------- Test runs ----------
# Tests must behave the same on any machine, whatever .env or the environment
# says (CI has no .env, so DEBUG is off there).
if TESTING:
    # The real, deliberately slow password hasher made the suite take minutes.
    PASSWORD_HASHERS = ['django.contrib.auth.hashers.MD5PasswordHasher']
    # The test client speaks plain HTTP; HTTPS redirects would turn every request into a 301.
    SECURE_SSL_REDIRECT = False
    SESSION_COOKIE_SECURE = False
    CSRF_COOKIE_SECURE = False
    # In-memory cache: the database cache table isn't created in the test database.
    CACHES = {'default': {'BACKEND': 'django.core.cache.backends.locmem.LocMemCache'}}
    # Production's storage needs the file list `collectstatic` writes during a
    # deploy; tests render admin pages without one.
    STORAGES = {**STORAGES, 'staticfiles': {'BACKEND': 'django.contrib.staticfiles.storage.StaticFilesStorage'}}
    # Never send real email from tests (Django's test runner also swaps in its outbox).
    EMAIL_BACKEND = 'django.core.mail.backends.locmem.EmailBackend'

# Errors go to the console, which Render shows under "Logs".
LOGGING = {
    'version': 1,
    'disable_existing_loggers': False,
    'handlers': {'console': {'class': 'logging.StreamHandler'}},
    'root': {'handlers': ['console'], 'level': 'WARNING'},
}

# Shared secret for the reminder URL that a scheduler (GitHub Actions) calls.
# Empty = the URL is switched off.
CRON_SECRET = os.environ.get('CRON_SECRET', '')
