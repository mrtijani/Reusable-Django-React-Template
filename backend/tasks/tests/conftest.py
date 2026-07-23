"""Fixtures shared by the tasks tests.

Reuses the org/owner fixtures from the organizations domain tests rather than
redefining organization-creation logic here: one owner, one org fixture, no
drift (same pattern as domains/billing/tests/conftest.py).
"""

from __future__ import annotations

from domains.organizations.tests.conftest import org, owner

__all__ = ["org", "owner"]
