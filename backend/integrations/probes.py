"""Concrete reachability probes for infrastructure dependencies.

Each probe returns a plain bool and swallows nothing — the domain layer decides
how to treat failures. The indirection through _redis_client and _celery_control
exists so tests can substitute fakes without patching third-party internals.
"""

from __future__ import annotations

from typing import Any

import redis
from django.conf import settings
from django.db import connection


def _redis_client() -> redis.Redis:
    return redis.Redis.from_url(settings.REDIS_URL)


def _celery_control() -> Any:
    # celery ships no py.typed marker/stubs, so `app.control` has no static
    # type to name here; `Any` is honest rather than a fabricated annotation.
    from config.celery import app

    return app.control


def probe_database() -> bool:
    """True when a trivial query round-trips."""
    with connection.cursor() as cursor:
        cursor.execute("SELECT 1")
        return cursor.fetchone() == (1,)


def probe_redis() -> bool:
    """True when Redis answers PING."""
    try:
        return bool(_redis_client().ping())
    except Exception:
        return False


def probe_celery() -> bool:
    """True when at least one Celery worker answers a ping within the timeout."""
    try:
        replies = _celery_control().ping(timeout=1.0)
    except Exception:
        return False
    return bool(replies)
