"""Backfill billing.* permissions onto existing organizations' system roles.

Phase 3 adds billing.view / billing.manage to the catalogue. New organizations
get them automatically because `services.create_organization` seeds system
roles from the live catalogue. Organizations created before Phase 3 have their
`RolePermission` rows already written, and `domains.access.services.resolve_permissions`
reads those stored rows rather than the catalogue, so pre-existing orgs need
this one-time grant.

This lives in its own module, rather than only inside the data migration file,
because a migration filename that starts with a digit cannot be imported as a
normal module — tests need a stable import path to exercise the same logic the
migration runs. Both the migration and its test import from here.
"""

from __future__ import annotations

from typing import Any

_GRANTS: dict[str, tuple[str, ...]] = {
    "Owner": ("billing.view", "billing.manage"),
    "Admin": ("billing.view", "billing.manage"),
    "Member": ("billing.view",),
}


def grant_billing_permissions(apps: Any, schema_editor: Any = None) -> None:
    """Grant billing.* permissions to every existing system role that lacks them.

    Idempotent via get_or_create: safe to run more than once, and safe to run
    against organizations that (via a race with this same migration, or a
    fresh org created mid-deploy) already hold these rows.
    """
    Role = apps.get_model("organizations", "Role")
    RolePermission = apps.get_model("organizations", "RolePermission")
    for role in Role.objects.filter(is_system=True, name__in=_GRANTS):
        for permission in _GRANTS[role.name]:
            RolePermission.objects.get_or_create(role=role, permission=permission)


def revoke_billing_permissions(apps: Any, schema_editor: Any = None) -> None:
    """Reverse of grant_billing_permissions, for migration rollback."""
    RolePermission = apps.get_model("organizations", "RolePermission")
    RolePermission.objects.filter(permission__startswith="billing.").delete()
