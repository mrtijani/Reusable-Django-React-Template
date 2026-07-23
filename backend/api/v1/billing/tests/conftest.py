"""Fixtures shared by the billing API tests.

`owner`/`org` are defined locally rather than imported from
domains.organizations.tests.conftest: the write-endpoint tests need `owner`
to be a genuinely login()-able account (active, verified, the auth conftest's
known password), which the organizations domain's own `owner` fixture is not.
The read-endpoint tests (test_read_endpoints.py) only ever force_authenticate,
so a login()-able owner works for both without maintaining two fixture sets.

`client_owner` is a cookie-authenticated APIClient built through the real
auth endpoints — login() — rather than force_authenticate, because the write
endpoints are CSRF-protected and reached with the auth cookie in production;
force_authenticate bypasses that machinery entirely and would prove nothing
about it.
"""

from __future__ import annotations

import datetime as dt
from collections.abc import Iterator

import pytest
from django.core.cache import cache
from rest_framework.test import APIClient

from api.v1.auth.tests.conftest import login, verified_user
from domains.accounts.models import User
from domains.organizations import services as org_services
from domains.organizations.models import Organization

__all__ = ["client_owner", "org", "owner"]

T0 = dt.datetime(2026, 1, 1, 12, 0, tzinfo=dt.UTC)


@pytest.fixture(autouse=True)
def _clear_throttle_state() -> Iterator[None]:
    """login() is throttled (login_email: 5/min); this file's conftest is not
    a subdirectory of api/v1/auth/tests, so that module's own autouse cache
    clear never runs here — every test that calls client_owner needs its own."""
    cache.clear()
    yield
    cache.clear()


@pytest.fixture
def owner() -> User:
    return verified_user(email="owner@example.com")


@pytest.fixture
def org(owner: User) -> Organization:
    return org_services.create_organization(name="Acme", owner=owner, now=T0)


@pytest.fixture
def client_owner(owner: User, org: Organization) -> APIClient:
    api = APIClient()
    login(api, email=owner.email)
    return api
