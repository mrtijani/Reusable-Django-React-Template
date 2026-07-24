"""Fixtures shared by the notifications domain tests.

Reuses the org/owner fixtures from the organizations tests rather than
redefining organization-creation logic here: one owner, one org fixture,
no drift — the same reasoning as domains/billing/tests/conftest.py.
"""

from __future__ import annotations

import pytest

from domains.accounts.models import User
from domains.organizations.tests.conftest import org, owner

__all__ = ["member", "org", "owner"]


@pytest.fixture
def member() -> User:
    """A second user, for asserting that fan-out and scoping are per-recipient."""
    return User.objects.create_user(email="member@example.com", password="pw-12345")
