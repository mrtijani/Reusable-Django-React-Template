"""Settings for automated test runs.

Uses a throwaway database and an in-memory Celery broker so tests never touch
real infrastructure.
"""

from .base import *  # noqa: F403

DEBUG = False

CELERY_TASK_ALWAYS_EAGER = True
CELERY_TASK_EAGER_PROPAGATES = True

PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]

# Tests get their own in-process cache rather than the Redis one base.py
# configures. Three reasons, in order of importance: a test run must never be
# able to write to — or flush — an environment's real cache; throttle tests need
# a store they can clear between tests without racing anything else; and the
# suite should not require a running Redis to pass. Test runs are single-process
# here, so LocMemCache's per-process nature costs nothing.
CACHES = {
    "default": {
        "BACKEND": "django.core.cache.backends.locmem.LocMemCache",
        "LOCATION": "test-cache",
    }
}
