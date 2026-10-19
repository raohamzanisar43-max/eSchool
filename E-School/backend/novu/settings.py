"""Django settings for the Novu Labs platform API.

Values in [brackets] are open items from the requirements baseline (section 8) and must be
replaced with confirmed business/legal details before launch.
"""
import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
env = os.environ.get

DEBUG = env('DJANGO_DEBUG', '1') == '1'
SECRET_KEY = env('DJANGO_SECRET_KEY') or ('dev-only-insecure-key' if DEBUG else None)
if not SECRET_KEY:
    raise RuntimeError('Set DJANGO_SECRET_KEY in production.')
ALLOWED_HOSTS = env('DJANGO_ALLOWED_HOSTS', 'localhost,127.0.0.1').split(',')
CSRF_TRUSTED_ORIGINS = [o for o in env('DJANGO_CSRF_TRUSTED_ORIGINS', 'http://localhost:5173').split(',') if o]

DATA_DIR = Path(env('DATA_DIR', BASE_DIR / 'data'))
DATA_DIR.mkdir(parents=True, exist_ok=True)

INSTALLED_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.messages',
    'django.contrib.sessions',
    'django.contrib.staticfiles',
    'saas',
]

MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
]

ROOT_URLCONF = 'novu.urls'
WSGI_APPLICATION = 'novu.wsgi.application'
APPEND_SLASH = False

TEMPLATES = [{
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
}]

if env('DB_ENGINE') == 'postgres':
    DATABASES = {'default': {
        'ENGINE': 'django.db.backends.postgresql', 'NAME': env('DB_NAME', 'novu'), 'USER': env('DB_USER', 'novu'),
        'PASSWORD': env('DB_PASSWORD', ''), 'HOST': env('DB_HOST', 'localhost'), 'PORT': env('DB_PORT', '5432'),
    }}
else:
    DATABASES = {'default': {'ENGINE': 'django.db.backends.sqlite3', 'NAME': DATA_DIR / 'novu.sqlite3'}}

AUTH_USER_MODEL = 'saas.User'
AUTH_PASSWORD_VALIDATORS = [
    {'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator', 'OPTIONS': {'min_length': 10}},
    {'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator'},
]
DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'
STATIC_URL = 'static/'

LANGUAGE_CODE = 'en-gb'
TIME_ZONE = 'Asia/Karachi'  # working-day SLA calculations use local Pakistan dates
USE_TZ = True

# Sessions and CSRF (the React app sends the csrftoken cookie back as X-CSRFToken).
SESSION_COOKIE_AGE = 7 * 24 * 3600
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = 'Lax'
SESSION_COOKIE_SECURE = not DEBUG
CSRF_COOKIE_SECURE = not DEBUG
CSRF_FAILURE_VIEW = 'saas.api.csrf_failure'
SECURE_CONTENT_TYPE_NOSNIFF = True
X_FRAME_OPTIONS = 'DENY'
SECURE_REFERRER_POLICY = 'strict-origin-when-cross-origin'

# Customer files and export bundles.
STORAGES = {
    'default': {'BACKEND': 'django.core.files.storage.FileSystemStorage', 'OPTIONS': {'location': DATA_DIR / 'storage'}},
    'staticfiles': {'BACKEND': 'django.contrib.staticfiles.storage.StaticFilesStorage'},
}
DATA_UPLOAD_MAX_MEMORY_SIZE = 8 * 1024 * 1024

# Email: console in development; set EMAIL_HOST etc. to deliver through SMTP. Every message is also kept in the outbox.
EMAIL_BACKEND = env('EMAIL_BACKEND', 'django.core.mail.backends.console.EmailBackend' if DEBUG else 'django.core.mail.backends.smtp.EmailBackend')
EMAIL_HOST = env('EMAIL_HOST', 'localhost')
EMAIL_PORT = int(env('EMAIL_PORT', '587'))
EMAIL_HOST_USER = env('EMAIL_HOST_USER', '')
EMAIL_HOST_PASSWORD = env('EMAIL_HOST_PASSWORD', '')
EMAIL_USE_TLS = env('EMAIL_USE_TLS', '1') == '1'
DEFAULT_FROM_EMAIL = env('DEFAULT_FROM_EMAIL', 'no-reply@novulabs.local')

REDIS_URL = env('REDIS_URL', '')
CACHES = ({'default': {'BACKEND': 'django.core.cache.backends.redis.RedisCache', 'LOCATION': REDIS_URL}}
          if REDIS_URL else {'default': {'BACKEND': 'django.core.cache.backends.locmem.LocMemCache'}})

# The built React app (npm run build) is served by Django when SERVE_FRONTEND=1.
FRONTEND_DIST = BASE_DIR.parent / 'frontend' / 'dist'
SERVE_FRONTEND = env('SERVE_FRONTEND', '1' if not DEBUG else '0') == '1'

LOGGING = {
    'version': 1, 'disable_existing_loggers': False,
    'handlers': {'console': {'class': 'logging.StreamHandler'}},
    'loggers': {'saas': {'handlers': ['console'], 'level': 'INFO'}},
}

NOVU = {
    'APP_URL': env('APP_URL', 'http://localhost:5173'),
    'OPERATOR': {
        'legalName': env('OPERATOR_LEGAL_NAME', '[SECP-registered legal name]'),
        'address': env('OPERATOR_ADDRESS', '[Registered office address]'),
        'supportEmail': env('SUPPORT_EMAIL', '[support email]'),
        'privacyEmail': env('PRIVACY_EMAIL', '[privacy email]'),
        'governingLaw': 'Pakistan',
    },
    'PAYMENTS': {
        # 'sandbox_local' simulates Safepay's hosted checkout and signed webhook inside this server.
        # 'safepay' calls Safepay; verify endpoints and signature scheme against Safepay's current docs first.
        'MODE': env('SAFEPAY_MODE', 'sandbox_local'),
        'SAFEPAY_API_BASE': env('SAFEPAY_API_BASE', 'https://sandbox.api.getsafepay.com'),
        'SAFEPAY_API_KEY': env('SAFEPAY_API_KEY', ''),
        'SAFEPAY_ENV': env('SAFEPAY_ENV', 'sandbox'),
        'WEBHOOK_SECRET': env('SAFEPAY_WEBHOOK_SECRET', 'dev-webhook-secret'),
        'BANK': {
            'accountTitle': env('BANK_ACCOUNT_TITLE', '[Account title]'),
            'bankName': env('BANK_NAME', '[Bank name]'),
            'iban': env('BANK_IBAN', '[IBAN]'),
        },
    },
    # Operational targets from FR-10 and FR-13. The 7-day window is voluntary (PR-01).
    'REFUND_WINDOW_DAYS': 7,
    'REFUND_RESPONSE_WORKDAYS': 7,
    'REFUND_INITIATE_WORKDAYS': 14,
    'RENEWAL_INVOICE_LEAD_DAYS': 7,
    'RENEWAL_GRACE_DAYS': 7,
    'STAFF_GRANT_MAX_HOURS': 8,
    'EXPORT_LINK_DAYS': 7,
}

if not DEBUG and NOVU['PAYMENTS']['MODE'] == 'sandbox_local':
    raise RuntimeError('SAFEPAY_MODE=sandbox_local lets anyone mark payments as paid. Configure Safepay for production.')
