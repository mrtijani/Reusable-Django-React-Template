"""Helpers for the auth endpoint tests.

These tests cover only what the domain cannot see: cookie flags, rotation,
blacklisting, CSRF, throttling, and status codes. Registration and reset rules
themselves are proven in domains/accounts/tests/.
"""

from __future__ import annotations

import datetime as dt
from collections.abc import Iterator
from typing import Any, cast
from unittest import mock

import pytest
from django.contrib.auth import get_user_model
from django.core.cache import cache
from rest_framework.test import APIClient

from config.celery import app as celery_app
from integrations.email.queued import _SEND_EMAIL_TASK_NAME

User = get_user_model()

T0 = dt.datetime(2026, 1, 1, 12, 0, tzinfo=dt.UTC)


@pytest.fixture(autouse=True)
def _clear_throttle_state() -> Iterator[None]:
    """DRF throttles live in the cache, which outlives a single test."""
    cache.clear()
    yield
    cache.clear()


@pytest.fixture
def client() -> APIClient:
    return APIClient()


@pytest.fixture
def outbox() -> Iterator[mock.MagicMock]:
    """Intercept the Celery enqueue so tests can read the emailed link.

    QueuedEmailSender resolves the task from Celery's registry by name at call
    time, so there is no module-level symbol to patch. We swap the registry
    entry itself, which is the exact object the adapter will look up — a mock
    stationed anywhere else would not observe what the adapter actually does.
    """
    with mock.patch.dict(celery_app.tasks, {_SEND_EMAIL_TASK_NAME: mock.MagicMock()}):
        yield cast(mock.MagicMock, celery_app.tasks[_SEND_EMAIL_TASK_NAME])


def link_token(outbox: mock.MagicMock, marker: str) -> str:
    """Pull the raw token out of the most recently enqueued message."""
    body: str = outbox.delay.call_args.kwargs["body"]
    return body.split(marker + "?token=")[1].split()[0]


def register(client: APIClient, email: str = "new@example.com", **extra: Any) -> Any:
    payload = {
        "email": email,
        "password": "pw-supersecret-12345",
        "first_name": "Ada",
        "last_name": "Lovelace",
        "organization_name": "Ada's Org",
        **extra,
    }
    return client.post("/api/v1/auth/register/", payload, format="json")


def verified_user(email: str = "a@example.com", password: str = "pw-supersecret-12345") -> Any:
    person = User.objects.create_user(email=email, password=password)
    person.is_active = True
    person.email_verified_at = person.date_joined
    person.save(update_fields=["is_active", "email_verified_at"])
    return person


def login(client: APIClient, email: str = "a@example.com") -> Any:
    return client.post(
        "/api/v1/auth/login/",
        {"email": email, "password": "pw-supersecret-12345"},
        format="json",
    )
