"""Settings shared by every environment.

No value that varies between environments may be hardcoded here. Read it from
the environment instead, and document it in the repository-root .env.example.
"""

from pathlib import Path

import environ  # type: ignore[import-untyped]  # django-environ ships no stubs/py.typed

BASE_DIR = Path(__file__).resolve().parent.parent.parent

env = environ.Env()

SECRET_KEY = env("DJANGO_SECRET_KEY", default="unsafe-default-overridden-per-environment")
DEBUG = env.bool("DJANGO_DEBUG", default=False)
ALLOWED_HOSTS = env.list("DJANGO_ALLOWED_HOSTS", default=["localhost", "127.0.0.1"])

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "rest_framework",
    "drf_spectacular",
    "rest_framework_simplejwt.token_blacklist",
    "corsheaders",
    "domains.accounts",
    "domains.organizations",
    "domains.billing",
    "domains.payments",
    "domains.notifications",
]

# Substituting the user model is only possible on a database that has never
# migrated with a different one. See the Phase 2 plan's Global Constraints.
AUTH_USER_MODEL = "accounts.User"

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "corsheaders.middleware.CorsMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"
WSGI_APPLICATION = "config.wsgi.application"
ASGI_APPLICATION = "config.asgi.application"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        # Notification email bodies live here rather than in an app templates
        # dir: they are delivery-layer presentation for events declared in
        # domains/, and domains/ may not contain templates at all.
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": env("POSTGRES_DB", default="app"),
        "USER": env("POSTGRES_USER", default="app"),
        "PASSWORD": env("POSTGRES_PASSWORD", default=""),
        "HOST": env("POSTGRES_HOST", default="postgres"),
        "PORT": env.int("POSTGRES_PORT", default=5432),
    }
}

REDIS_URL = env("REDIS_URL", default="redis://redis:6379/0")

# --- Cache ------------------------------------------------------------------
# Django's default is LocMemCache, which is PER PROCESS. DRF's SimpleRateThrottle
# keeps its counters in this cache, so under the default every extra worker
# multiplies the effective rate limit and a restart forgets all of it — a login
# throttle that is not shared is not a throttle. Redis is already in the stack.
#
# Database 3 deliberately: 0 is REDIS_URL's general-purpose database, 1 is the
# Celery broker and 2 the result backend. Sharing one would let a routine cache
# flush destroy queued tasks.
CACHE_URL = env("CACHE_URL", default="redis://redis:6379/3")

CACHES = {
    "default": {
        "BACKEND": "django.core.cache.backends.redis.RedisCache",
        "LOCATION": CACHE_URL,
    }
}

CELERY_BROKER_URL = env("CELERY_BROKER_URL", default="redis://redis:6379/1")
CELERY_RESULT_BACKEND = env("CELERY_RESULT_BACKEND", default="redis://redis:6379/2")
CELERY_TASK_TRACK_STARTED = True
CELERY_TASK_TIME_LIMIT = 300

# --- Email ------------------------------------------------------------------
# EMAIL_BACKEND_ADAPTER selects the integrations/email/ implementation the
# application uses. It is NOT Django's EMAIL_BACKEND, which the smtp adapter
# delegates to; the two are different layers and both may be set.
EMAIL_BACKEND_ADAPTER = env("EMAIL_BACKEND_ADAPTER", default="console")
DEFAULT_FROM_EMAIL = env("DEFAULT_FROM_EMAIL", default="no-reply@localhost")
EMAIL_HOST = env("EMAIL_HOST", default="localhost")
EMAIL_PORT = env.int("EMAIL_PORT", default=1025)
EMAIL_HOST_USER = env("EMAIL_HOST_USER", default="")
EMAIL_HOST_PASSWORD = env("EMAIL_HOST_PASSWORD", default="")
EMAIL_USE_TLS = env.bool("EMAIL_USE_TLS", default=False)

# --- Payments / Billing ------------------------------------------------------
# PAYMENT_GATEWAY_ADAPTER selects the integrations/paystack/ implementation the
# application uses (mirrors EMAIL_BACKEND_ADAPTER above): "stub" is a
# deterministic, no-network implementation for dev/test; "paystack" makes real
# calls against PAYSTACK_BASE_URL using PAYSTACK_SECRET_KEY.
PAYMENT_GATEWAY_ADAPTER = env("PAYMENT_GATEWAY_ADAPTER", default="stub")
PAYSTACK_SECRET_KEY = env("PAYSTACK_SECRET_KEY", default="")
PAYSTACK_PUBLIC_KEY = env("PAYSTACK_PUBLIC_KEY", default="")
PAYSTACK_BASE_URL = env("PAYSTACK_BASE_URL", default="https://api.paystack.co")
BILLING_CURRENCY = env("BILLING_CURRENCY", default="NGN")
BILLING_GRACE_DAYS = env.int("BILLING_GRACE_DAYS", default=3)
# Payments left PENDING longer than this are stale enough that the reconcile
# task re-checks them against the gateway directly: the checkout redirect or
# webhook that would normally settle them may simply never have arrived.
RECONCILE_PENDING_AFTER_MINUTES = env.int("RECONCILE_PENDING_AFTER_MINUTES", default=30)
# Paystack has no zero-charge card tokenization. Trials obtain a reusable
# authorization by charging this amount (minor units) at checkout; the first
# full charge happens at trial end. Documented simplification — a product may
# raise this or refund it. See integrations/paystack/gateway.py.
BILLING_CARD_AUTH_AMOUNT = env.int("BILLING_CARD_AUTH_AMOUNT", default=5000)

# --- Notifications -----------------------------------------------------------
# How many days ahead of a renewal the reminder task notifies. Read by the BEAT
# and WORKER processes, not the web process — see scripts/test.sh's worker
# env-delivery guard.
NOTIFY_RENEWAL_LEAD_DAYS = env.int("NOTIFY_RENEWAL_LEAD_DAYS", default=3)

# A delivery still PENDING this long after being written was almost certainly
# never enqueued: its on_commit callback did not run (process killed between
# COMMIT and callback) or the broker was unreachable when it did. The sweep
# re-enqueues it. Mirrors RECONCILE_PENDING_AFTER_MINUTES in the billing block.
NOTIFY_DELIVERY_STALE_AFTER_MINUTES = env.int("NOTIFY_DELIVERY_STALE_AFTER_MINUTES", default=15)

REST_FRAMEWORK = {
    "DEFAULT_PAGINATION_CLASS": "rest_framework.pagination.PageNumberPagination",
    "PAGE_SIZE": 25,
    "DEFAULT_RENDERER_CLASSES": ["rest_framework.renderers.JSONRenderer"],
    "DEFAULT_SCHEMA_CLASS": "drf_spectacular.openapi.AutoSchema",
    "EXCEPTION_HANDLER": "api.v1.errors.api_exception_handler",
    "DEFAULT_AUTHENTICATION_CLASSES": ["api.v1.authentication.CookieJWTAuthentication"],
    # Default-deny: a view that forgets permission_classes must fail closed, not
    # open. Every view that needs to be reachable anonymously (health check,
    # auth endpoints, the OpenAPI schema/docs views) declares AllowAny
    # explicitly rather than relying on this default.
    "DEFAULT_PERMISSION_CLASSES": ["rest_framework.permissions.IsAuthenticated"],
    # No DEFAULT_THROTTLE_CLASSES: throttling is opted into per view, because a
    # blanket throttle on every endpoint is the kind of default that gets
    # removed wholesale the first time it inconveniences someone.
    "DEFAULT_THROTTLE_RATES": {
        "login_ip": "20/min",
        "login_email": "5/min",
        "register_ip": "10/hour",
        "register_email": "3/hour",
        "password_reset_ip": "10/hour",
        "password_reset_email": "3/hour",
        "verification_ip": "20/hour",
        "verification_email": "5/hour",
    },
}

# The generated schema is the API's published contract, so it is described here
# rather than left to drf-spectacular's placeholder defaults.
SPECTACULAR_SETTINGS = {
    "TITLE": "Project API",
    "DESCRIPTION": "Replace this description in the product generated from the template.",
    "VERSION": "1.0.0",
    "SERVE_INCLUDE_SCHEMA": False,
    "SCHEMA_PATH_PREFIX": "/api/v1",
    "COMPONENT_SPLIT_REQUEST": True,
}

CORS_ALLOWED_ORIGINS = env.list(
    "CORS_ALLOWED_ORIGINS",
    default=["http://localhost:5173", "http://localhost:4321"],
)

import datetime as dt  # noqa: E402  (grouped with the JWT settings it serves)

# --- Session tokens ---------------------------------------------------------
# Short access tokens keep the damage window small; long refresh tokens keep
# users logged in. Rotation plus blacklisting is what turns a stateless JWT into
# something that can actually be revoked at logout.
SIMPLE_JWT = {
    "ACCESS_TOKEN_LIFETIME": dt.timedelta(minutes=env.int("JWT_ACCESS_LIFETIME_MINUTES", 15)),
    "REFRESH_TOKEN_LIFETIME": dt.timedelta(days=env.int("JWT_REFRESH_LIFETIME_DAYS", 14)),
    "ROTATE_REFRESH_TOKENS": True,
    "BLACKLIST_AFTER_ROTATION": True,
    "UPDATE_LAST_LOGIN": False,
    "SIGNING_KEY": SECRET_KEY,
    "AUTH_HEADER_TYPES": ("Bearer",),
}

# --- Auth cookies -----------------------------------------------------------
# Both cookies are httpOnly and set by the delivery layer only. SameSite=Lax
# requires the app and the API to be same-site in production (app.example.com
# and api.example.com); hosting them on different registrable domains forces
# SameSite=None and materially weakens the CSRF story. See .env.example.
AUTH_COOKIE_ACCESS_NAME = env("AUTH_COOKIE_ACCESS_NAME", default="access")
AUTH_COOKIE_REFRESH_NAME = env("AUTH_COOKIE_REFRESH_NAME", default="refresh")
AUTH_COOKIE_SECURE = env.bool("AUTH_COOKIE_SECURE", default=False)
AUTH_COOKIE_SAMESITE = env("AUTH_COOKIE_SAMESITE", default="Lax")
AUTH_COOKIE_DOMAIN = env("AUTH_COOKIE_DOMAIN", default=None)
# The refresh cookie is path-scoped so it is not attached to ordinary API calls
# and therefore is not exposed on every request.
AUTH_COOKIE_REFRESH_PATH = env("AUTH_COOKIE_REFRESH_PATH", default="/api/v1/auth/refresh/")

# --- Links emailed to users -------------------------------------------------
# These point at the React app, not the API: the user clicks into a screen that
# then posts the token back here.
PUBLIC_APP_URL = env("PUBLIC_APP_URL", default="http://localhost:5173")
EMAIL_VERIFICATION_URL = env("EMAIL_VERIFICATION_URL", default=f"{PUBLIC_APP_URL}/verify")
PASSWORD_RESET_URL = env("PASSWORD_RESET_URL", default=f"{PUBLIC_APP_URL}/reset-password")
# A setting rather than request.build_absolute_uri(): the invitation link must
# land on the React app, and the API's own host is frequently not that host
# (internal Compose name, private load-balancer address, different domain).
INVITATION_URL = env("INVITATION_URL", default=f"{PUBLIC_APP_URL}/invitations/accept")

# Origins trusted to submit unsafe requests. Django checks this before the CSRF
# token, so a missing entry rejects every POST with a bare 403 and no clue why.
CSRF_TRUSTED_ORIGINS = env.list("CSRF_TRUSTED_ORIGINS", default=CORS_ALLOWED_ORIGINS)
CORS_ALLOW_CREDENTIALS = True

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

LANGUAGE_CODE = "en-us"
TIME_ZONE = "UTC"
USE_I18N = True
USE_TZ = True

STATIC_URL = "static/"

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {
        "verbose": {"format": "{levelname} {asctime} {name} {message}", "style": "{"},
    },
    "handlers": {
        "console": {"class": "logging.StreamHandler", "formatter": "verbose"},
    },
    "root": {"handlers": ["console"], "level": env("DJANGO_LOG_LEVEL", default="INFO")},
}
