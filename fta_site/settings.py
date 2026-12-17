import os
from pathlib import Path
from dotenv import load_dotenv
from django.core.exceptions import ImproperlyConfigured

load_dotenv()

# Build paths inside the project like this: BASE_DIR / 'subdir'.
BASE_DIR = Path(__file__).resolve().parent.parent


# ==============================================================================
# SECURITY SETTINGS
# ==============================================================================

DEBUG = os.getenv('DEBUG', 'False') == 'True'

SECRET_KEY = os.getenv('SECRET_KEY')
if not SECRET_KEY:
    if not DEBUG:
        raise ImproperlyConfigured(
            'SECRET_KEY must be set when DEBUG is disabled.'
        )
    SECRET_KEY = 'django-insecure-local-development-key'

DEFAULT_ALLOWED_HOSTS = [
    '127.0.0.1',
    'localhost',
    '0.0.0.0',
    '::1',
    '[::1]',
    'testserver',
    'fhtafiji.org',
    'www.fhtafiji.org',
    'fpspafiji.pythonanywhere.com',
]
ALLOWED_HOSTS = list(dict.fromkeys(
    DEFAULT_ALLOWED_HOSTS
    + [
        host.strip()
        for host in os.getenv('ALLOWED_HOSTS', '').split(',')
        if host.strip()
    ]
))

CSRF_TRUSTED_ORIGINS = [
    origin.strip()
    for origin in os.getenv('CSRF_TRUSTED_ORIGINS', '').split(',')
    if origin.strip()
]
# Security settings for production
if not DEBUG:
    SECURE_SSL_REDIRECT = True
    SECURE_HSTS_SECONDS = 31536000  # 1 year
    SECURE_HSTS_INCLUDE_SUBDOMAINS = True
    SECURE_HSTS_PRELOAD = True
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True


# ==============================================================================
# APPLICATION DEFINITION
# ==============================================================================

DJANGO_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    'django.contrib.humanize',
    'django.contrib.sites',
]

THIRD_PARTY_APPS = [
    'accounts',
    'django_ckeditor_5',
    'allauth',
    'allauth.account',
    'allauth.socialaccount',
]

LOCAL_APPS = [
    'mainapp',
    'news',
    'events',
    'reps',
    'membership',
    'staff_members',
    'helpdesk',
    'widget_tweaks',
    'documents',
    'training',
]

INSTALLED_APPS = DJANGO_APPS + THIRD_PARTY_APPS + LOCAL_APPS

SITE_ID = 1

# ==============================================================================
# AUTHENTICATION & ALLAUTH SETTINGS
# ==============================================================================

AUTH_USER_MODEL = 'accounts.CustomUser'

HELPDESK_CUSTOM_USER_MODEL = 'accounts.CustomUser'
HELPDESK_CUSTOM_FIELDS = {
    'user': 'accounts.CustomUser',
}

LOGIN_REDIRECT_URL = 'home'  # Where to redirect after login
LOGOUT_REDIRECT_URL = 'home'  # Where to redirect after logout
LOGIN_URL = 'login'  # Where to redirect if login is required


# ==============================================================================
# MIDDLEWARE SETTINGS
# ==============================================================================

MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'accounts.middleware.MemberPresenceMiddleware',
    'accounts.middleware.PendingMemberApprovalMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
    'allauth.account.middleware.AccountMiddleware',
]


# ==============================================================================
# URL & TEMPLATE CONFIGURATION
# ==============================================================================

ROOT_URLCONF = 'fta_site.urls'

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
                #'mainapp.context_processors.site_settings',  # Add if you have custom context processors
            ],
        },
    },
]

WSGI_APPLICATION = 'fta_site.wsgi.application'


# ==============================================================================
# DATABASE CONFIGURATION
# ==============================================================================

database_url = os.getenv('DATABASE_URL', '').strip()

if database_url:
    from urllib.parse import parse_qs, urlparse

    parsed_database = urlparse(database_url)
    database_scheme = parsed_database.scheme.lower()
    database_engines = {
        'postgres': 'django.db.backends.postgresql',
        'postgresql': 'django.db.backends.postgresql',
        'sqlite': 'django.db.backends.sqlite3',
    }
    if database_scheme not in database_engines:
        raise ImproperlyConfigured(
            f'Unsupported DATABASE_URL scheme: {parsed_database.scheme}'
        )

    if database_scheme == 'sqlite':
        database_name = parsed_database.path
    else:
        database_name = parsed_database.path.lstrip('/')

    if database_scheme == 'sqlite':
        DATABASES = {
            'default': {
                'ENGINE': database_engines[database_scheme],
                'NAME': (
                    BASE_DIR / database_name
                    if not database_name.startswith('/')
                    else database_name
                ),
            }
        }
    else:
        database_options = parse_qs(parsed_database.query)
        DATABASES = {
            'default': {
                'ENGINE': database_engines[database_scheme],
                'NAME': database_name,
                'USER': parsed_database.username or '',
                'PASSWORD': parsed_database.password or '',
                'HOST': parsed_database.hostname or '',
                'PORT': parsed_database.port or '',
                'CONN_MAX_AGE': int(os.getenv('DB_CONN_MAX_AGE', '600')),
            }
        }
        if database_options.get('sslmode'):
            DATABASES['default']['OPTIONS'] = {
                'sslmode': database_options['sslmode'][0],
            }
elif os.getenv('DB_HOST') and os.getenv('DB_NAME'):
    database_config = {
        'default': {
            'ENGINE': 'django.db.backends.postgresql',
            'NAME': os.getenv('DB_NAME'),
            'USER': os.getenv('DB_USER', ''),
            'PASSWORD': os.getenv('DB_PASSWORD', ''),
            'HOST': os.getenv('DB_HOST'),
            'PORT': os.getenv('DB_PORT', '5432'),
            'CONN_MAX_AGE': int(os.getenv('DB_CONN_MAX_AGE', '600')),
        }
    }
    db_sslmode = os.getenv('DB_SSLMODE', '').strip()
    if db_sslmode:
        database_config['default']['OPTIONS'] = {'sslmode': db_sslmode}
    DATABASES = database_config
else:
    if not DEBUG:
        raise ImproperlyConfigured(
            'DATABASE_URL or DB_HOST and DB_NAME must be set when DEBUG is disabled.'
        )
    DATABASES = {
        'default': {
            'ENGINE': 'django.db.backends.sqlite3',
            'NAME': BASE_DIR / 'db.sqlite3',
        }
    }



# ==============================================================================
# PASSWORD VALIDATION
# ==============================================================================

AUTH_PASSWORD_VALIDATORS = [
    {
        'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator',
        'OPTIONS': {
            'min_length': 8,
        }
    },
    {
        'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator',
    },
]


def env_bool(name, default=False):
    value = os.getenv(name)
    if value is None:
        return default
    return value.strip().lower() in {'1', 'true', 'yes', 'on'}


EMAIL_HOST = os.getenv('EMAIL_HOST', '').strip()
EMAIL_PORT = int(os.getenv('EMAIL_PORT', '587'))
EMAIL_HOST_USER = os.getenv('EMAIL_HOST_USER', '').strip()
EMAIL_HOST_PASSWORD = os.getenv('EMAIL_HOST_PASSWORD', '')
EMAIL_USE_TLS = env_bool('EMAIL_USE_TLS', True)
EMAIL_USE_SSL = env_bool('EMAIL_USE_SSL', False)
DEFAULT_FROM_EMAIL = os.getenv(
    'DEFAULT_FROM_EMAIL',
    os.getenv('EMAIL_HOST_USER', 'noreply@example.com'),
)

if DEBUG:
    EMAIL_BACKEND = 'django.core.mail.backends.console.EmailBackend'
else:
    if not EMAIL_HOST:
        raise ImproperlyConfigured(
            'EMAIL_HOST must be set when DEBUG is disabled.'
        )
    if EMAIL_USE_TLS and EMAIL_USE_SSL:
        raise ImproperlyConfigured(
            'EMAIL_USE_TLS and EMAIL_USE_SSL cannot both be enabled.'
        )
    EMAIL_BACKEND = 'django.core.mail.backends.smtp.EmailBackend'

REGISTRATION_NOTIFICATION_EMAILS = [
    email.strip()
    for email in os.getenv('REGISTRATION_NOTIFICATION_EMAILS', '').split(',')
    if email.strip()
]


# ==============================================================================
# INTERNATIONALIZATION
# ==============================================================================

LANGUAGE_CODE = 'en-us'

TIME_ZONE = 'Pacific/Fiji'  # More appropriate for Fiji Head Teachers Association

USE_I18N = True

USE_TZ = True


# ==============================================================================
# STATIC & MEDIA FILES
# ==============================================================================

STATIC_URL = '/static/'
STATICFILES_DIRS = [BASE_DIR / 'static']
STATIC_ROOT = BASE_DIR / 'staticfiles'

MEDIA_URL = '/media/'
MEDIA_ROOT = BASE_DIR / 'media'

# Uploaded documents may be as large as 80 MB. Larger multipart bodies are
# rejected before they reach the document form.
DATA_UPLOAD_MAX_MEMORY_SIZE = 82 * 1024 * 1024

# Django 5.x uses STORAGES (STATICFILES_STORAGE was removed).
STORAGES = {
    'default': {
        'BACKEND': 'django.core.files.storage.FileSystemStorage',
    },
    'staticfiles': {
        'BACKEND': (
            'django.contrib.staticfiles.storage.StaticFilesStorage'
            if DEBUG
            else 'django.contrib.staticfiles.storage.ManifestStaticFilesStorage'
        ),
    },
}



# ==============================================================================
# CKEDITOR 5 CONFIGURATION
# ==============================================================================

CKEDITOR_5_FILE_STORAGE = 'fta_site.storage.CKEditor5MediaStorage'
CKEDITOR_5_FILE_UPLOAD_PERMISSION = 'staff'
CKEDITOR_5_UPLOAD_FILE_TYPES = ['jpg', 'jpeg', 'png', 'gif', 'bmp', 'webp']
CKEDITOR_5_MAX_FILE_SIZE = 50 * 1024 * 1024

CKEDITOR_5_CONFIGS = {
    'default': {
        'toolbar': [
            'heading', '|',
            'bold', 'italic', 'underline', 'strikethrough', 'link', '|',
            'bulletedList', 'numberedList', 'blockQuote', '|',
            'insertTable', 'imageUpload', 'mediaEmbed', '|',
            'undo', 'redo',
        ],
        'height': 350,
        'width': '100%',
        'image': {
            'toolbar': [
                'imageTextAlternative',
                'toggleImageCaption',
                'imageStyle:inline',
                'imageStyle:block',
                'imageStyle:side',
            ],
        },
        'table': {
            'contentToolbar': [
                'tableColumn',
                'tableRow',
                'mergeTableCells',
                'tableProperties',
                'tableCellProperties',
            ],
        },
    },
    'basic': {
        'toolbar': [
            'heading', '|',
            'bold', 'italic', 'link', '|',
            'bulletedList', 'numberedList', '|',
            'undo', 'redo',
        ],
        'height': 220,
        'width': '100%',
    },
}


# TinyMCE configuration (if using)
TINYMCE_DEFAULT_CONFIG = {
    'height': 360,
    'width': '100%',
    'cleanup_on_startup': True,
    'custom_undo_redo_levels': 20,
    'selector': 'textarea',
    'theme': 'modern',
    'plugins': '''
        textcolor save link image media preview codesample contextmenu
        table code lists fullscreen  insertdatetime  nonbreaking
        contextmenu directionality searchreplace wordcount visualblocks
        visualchars code fullscreen autolink lists  charmap print  hr
        anchor pagebreak
    ''',
    'toolbar1': '''
        fullscreen preview bold italic underline | fontselect,
        fontsizeselect  | forecolor backcolor | alignleft alignright |
        aligncenter alignjustify | indent outdent | bullist numlist table |
        | link image media | codesample |
    ''',
    'toolbar2': '''
        visualblocks visualchars |
        charmap hr pagebreak nonbreaking anchor |  code |
    ''',
    'contextmenu': 'formats | link image',
    'menubar': True,
    'statusbar': True,
}

# ==============================================================================
# DEFAULT AUTO FIELD & LOGGING
# ==============================================================================

DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'

# Logging configuration
LOGGING = {
    'version': 1,
    'disable_existing_loggers': False,
    'formatters': {
        'verbose': {
            'format': '{levelname} {asctime} {module} {process:d} {thread:d} {message}',
            'style': '{',
        },
        'simple': {
            'format': '{levelname} {message}',
            'style': '{',
        },
    },
    'handlers': {
        'console': {
            'level': 'INFO',
            'class': 'logging.StreamHandler',
            'formatter': 'simple'
        },
        'file': {
            'level': 'WARNING',
            'class': 'logging.FileHandler',
            'filename': BASE_DIR / 'django_errors.log',
            'formatter': 'verbose',
        },
    },
    'root': {
        'handlers': ['console'],
        'level': 'WARNING',
    },
    'loggers': {
        'django': {
            'handlers': ['console', 'file'],
            'level': os.getenv('DJANGO_LOG_LEVEL', 'INFO'),
            'propagate': False,
        },
    },
}


# ==============================================================================
# CUSTOM SETTINGS
# ==============================================================================

# Custom settings for your application
FTA_SETTINGS = {
    'SITE_NAME': 'Fiji Head Teachers Association',
    'SITE_ACRONYM': 'FHTA',
    'CONTACT_EMAIL': 'elikibula@gmail.com',
    'SUPPORT_EMAIL': 'elikibula@gmail.com',
    'MEMBERSHIP_FEE': 50.00,
}

# Cache configuration (for production)
REDIS_URL = os.getenv('REDIS_URL', '').strip()
if REDIS_URL:
    CACHES = {
        'default': {
            'BACKEND': 'django.core.cache.backends.redis.RedisCache',
            'LOCATION': REDIS_URL,
        }
    }
elif not DEBUG:
    CACHES = {
        'default': {
            'BACKEND': 'django.core.cache.backends.locmem.LocMemCache',
            'LOCATION': 'production-fallback-cache',
        }
    }
else:
    CACHES = {
        'default': {
            'BACKEND': 'django.core.cache.backends.locmem.LocMemCache',
            'LOCATION': 'unique-snowflake',
        }
    }

# Session settings
SESSION_ENGINE = 'django.contrib.sessions.backends.db'
SESSION_COOKIE_AGE = 1209600  # 2 weeks in seconds
SESSION_COOKIE_HTTPONLY = True

# CSRF settings
CSRF_COOKIE_HTTPONLY = True
CSRF_COOKIE_SAMESITE = 'Lax'

# X-Frame options
X_FRAME_OPTIONS = 'DENY'

# Security headers
SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_BROWSER_XSS_FILTER = True
# YouTube embeds require the embedding site's origin as client identification.
# This sends only the origin (never the full path/query) to cross-origin players.
SECURE_REFERRER_POLICY = 'strict-origin-when-cross-origin'




