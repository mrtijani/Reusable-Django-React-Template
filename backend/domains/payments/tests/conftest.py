"""Fixtures shared by the payments domain tests.

Reuses the org/owner fixtures from the organizations tests rather than
redefining organization-creation logic here: one owner, one org fixture,
no drift.
"""

from __future__ import annotations

from domains.organizations.tests.conftest import org, owner

__all__ = ["org", "owner"]
