from .settings import *
from django.core.exceptions import ImproperlyConfigured

# -----------------------------------------
# Production environment
# -----------------------------------------

DEBUG = False

# -----------------------------------------
# Allowed hosts
# -----------------------------------------

RENDER_EXTERNAL_HOSTNAME = os.getenv(
    "RENDER_EXTERNAL_HOSTNAME", ""
)

if RENDER_EXTERNAL_HOSTNAME:
    ALLOWED_HOSTS = [
        *ALLOWED_HOSTS,
        RENDER_EXTERNAL_HOSTNAME,
    ]

CSRF_TRUSTED_ORIGINS = [
    origin.strip()
    for origin in os.getenv(
        "CSRF_TRUSTED_ORIGINS", ""
    ).split(",")
    if origin.strip()
]

if RENDER_EXTERNAL_HOSTNAME:
    CSRF_TRUSTED_ORIGINS.append(
        f"https://{RENDER_EXTERNAL_HOSTNAME}"
    )

# -----------------------------------------
# Production applications
# -----------------------------------------

INSTALLED_APPS = [
    *INSTALLED_APPS,
    "cloudinary",
    "cloudinary_storage",
    "anymail",
]

# -----------------------------------------
# WhiteNoise middleware
# -----------------------------------------

MIDDLEWARE = [
    *MIDDLEWARE
]

MIDDLEWARE.insert(
    1,
    "whitenoise.middleware.WhiteNoiseMiddleware",
)

# -----------------------------------------
# Static and media file storage
# -----------------------------------------

if not os.getenv("CLOUDINARY_URL"):
    raise ImproperlyConfigured(
        "CLOUDINARY_URL must be configured."
    )

CLOUDINARY_STORAGE = {
    "SECURE": True,
}

STORAGES = {
    "default": {
        "BACKEND": (
            "cloudinary_storage.storage."
            "MediaCloudinaryStorage"
        ),
    },
    "staticfiles": {
        "BACKEND": (
            "whitenoise.storage."
            "CompressedManifestStaticFilesStorage"
        ),
    },
}

# -----------------------------------------
# Database connections
# -----------------------------------------

DATABASES = {
    "default": dj_database_url.parse(
        os.environ["DATABASE_URL"],
        conn_max_age=60,
        conn_health_checks=True,
    )
}

# -----------------------------------------
# HTTPS and security
# -----------------------------------------

SECURE_PROXY_SSL_HEADER = (
    "HTTP_X_FORWARDED_PROTO",
    "https",
)

SECURE_SSL_REDIRECT = True

SESSION_COOKIE_SECURE = True

CSRF_COOKIE_SECURE = True

SECURE_CONTENT_TYPE_NOSNIFF = True

SECURE_HSTS_SECONDS = 3600

X_FRAME_OPTIONS = "DENY"

# -----------------------------------------
# Transactional email
# -----------------------------------------

EMAIL_BACKEND = (
    "anymail.backends.brevo.EmailBackend"
)

ANYMAIL = {
    "BREVO_API_KEY": os.getenv(
        "BREVO_API_KEY", ""
    ),
}

DEFAULT_FROM_EMAIL = os.getenv(
    "DEFAULT_FROM_EMAIL", ""
)

SERVER_EMAIL = DEFAULT_FROM_EMAIL