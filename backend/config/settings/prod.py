"""Production settings.

Fails at import time when a required secret is absent. A template that silently
falls back to an insecure default ships that vulnerability into every product
built from it, so the failure is deliberate and loud.
"""

import os

from .base import *  # noqa: F403

DEBUG = False

_INSECURE_DEFAULTS = frozenset(
    {
        "",
        "unsafe-default-overridden-per-environment",
        "insecure-local-development-key-do-not-use-in-production",
    }
)

REQUIRED_SECRETS = ("DJANGO_SECRET_KEY", "POSTGRES_PASSWORD", "PAYSTACK_SECRET_KEY")


class MissingSecretError(RuntimeError):
    """Raised when production configuration is incomplete."""


def _require_secrets() -> None:
    missing = [
        name for name in REQUIRED_SECRETS if os.environ.get(name, "").strip() in _INSECURE_DEFAULTS
    ]
    if missing:
        raise MissingSecretError(
            "Refusing to start: these environment variables are missing or still set to "
            f"an insecure development default: {', '.join(sorted(missing))}"
        )


_require_secrets()

SECRET_KEY = os.environ["DJANGO_SECRET_KEY"]

SECURE_SSL_REDIRECT = True
SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True
# Production is HTTPS-only (SECURE_SSL_REDIRECT above), so the auth cookies are
# Secure regardless of what the environment says.
AUTH_COOKIE_SECURE = True
SECURE_HSTS_SECONDS = 31536000
SECURE_HSTS_INCLUDE_SUBDOMAINS = True
SECURE_HSTS_PRELOAD = True
SECURE_CONTENT_TYPE_NOSNIFF = True
X_FRAME_OPTIONS = "DENY"
