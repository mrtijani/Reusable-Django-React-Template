"""Helpers for the auth endpoint tests.

These tests cover only what the domain cannot see: cookie flags, rotation,
blacklisting, CSRF, throttling, and status codes. Registration and reset rules
themselves are proven in domains/accounts/tests/.
"""

from __future__ import annotations

from collections.abc import Iterator
from typing import Any
from unittest import mock

import pytest
from django.contrib.auth import get_user_model
from django.core.cache import cache
from rest_framework.test import APIClient

User = get_user_model()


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
    """Intercept the Celery enqueue so tests can read the emailed link."""
    with mock.patch("integrations.email.queued.send_email_task") as task:
        yield task


def link_token(outbox: mock.MagicMock, marker: str) -> str:
    """Pull the raw token out of the most recently enqueued message."""
    body: str = outbox.delay.call_args.kwargs["body"]
    return body.split(marker + "?token=")[1].split()[0]


def register(client: APIClient, email: str = "new@example.com", **extra: Any) -> Any:
    payload = {"email": email, "password": "pw-supersecret-12345", **extra}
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
