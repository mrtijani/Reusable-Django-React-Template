"""The billing.* backfill grants existing orgs' system roles the new permissions.

Adding billing.view/billing.manage to the catalogue only affects organizations
created afterward, because resolve_permissions reads stored RolePermission
rows, not the live catalogue (see domains/access/services.py). This test
proves the migration's backfill function repairs an organization created
before Phase 3 existed, simulated here by stripping the billing rows that
fresh seeding now adds.
"""

from __future__ import annotations

import datetime as dt

import pytest
from django.apps import apps

from domains.accounts.models import User
from domains.organizations import services
from domains.organizations.models import Organization, Role, RolePermission
from domains.organizations.permission_backfill import grant_billing_permissions

pytestmark = pytest.mark.django_db


def _perms(org: Organization, role_name: str) -> set[str]:
    role = Role.objects.get(organization=org, name=role_name, is_system=True)
    return set(RolePermission.objects.filter(role=role).values_list("permission", flat=True))


def test_backfill_grants_billing_to_existing_system_roles(owner: User) -> None:
    org = services.create_organization(
        name="Acme", owner=owner, now=dt.datetime(2026, 1, 1, tzinfo=dt.UTC)
    )
    # Simulate a pre-Phase-3 org: strip billing rows that fresh seeding now adds.
    RolePermission.objects.filter(permission__startswith="billing.").delete()
    assert _perms(org, "Owner") & {"billing.view", "billing.manage"} == set()

    grant_billing_permissions(apps)

    assert {"billing.view", "billing.manage"} <= _perms(org, "Owner")
    assert {"billing.view", "billing.manage"} <= _perms(org, "Admin")
    assert _perms(org, "Member") & {"billing.view", "billing.manage"} == {"billing.view"}
