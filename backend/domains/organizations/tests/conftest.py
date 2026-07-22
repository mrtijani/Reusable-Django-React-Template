"""Fixtures shared by the organizations domain tests.

The email sender is the fake from the accounts domain rather than a second copy:
one fake, one contract, no drift.
"""

from __future__ import annotations

import datetime as dt

import pytest

from domains.accounts.models import User
from domains.organizations import services
from domains.organizations.models import Organization

T0 = dt.datetime(2026, 1, 1, 12, 0, tzinfo=dt.UTC)


@pytest.fixture
def owner() -> User:
    return User.objects.create_user(email="owner@example.com", password="pw-12345")


@pytest.fixture
def org(owner: User) -> Organization:
    return services.create_organization(name="Acme", owner=owner, now=T0)
