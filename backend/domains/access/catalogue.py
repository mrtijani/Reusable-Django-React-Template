"""The permission vocabulary.

Roles live in the database so an administrator can invent one without a deploy.
The strings those roles may reference are declared here, in code, because a
permission nothing checks is not a permission — it is a typo that grants
nothing, forever, silently.

validate() is what converts that silent failure into a write-time error: a role
can only ever be saved holding permissions this module knows about.

Products extend PERMISSIONS. Phase 3 adds billing.* to this same structure,
which is why permission checking is a separate domain from organizations.

This module imports nothing from domains/ — it is a leaf, so both
domains/organizations and domains/access/services can depend on it without a
cycle.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from types import MappingProxyType
from typing import Final


class UnknownPermission(Exception):
    """A permission string that is not in the catalogue."""


ORG_VIEW: Final = "org.view"
ORG_MANAGE: Final = "org.manage"
ORG_DELETE: Final = "org.delete"
ORG_MEMBERS_VIEW: Final = "org.members.view"
ORG_MEMBERS_INVITE: Final = "org.members.invite"
ORG_MEMBERS_REMOVE: Final = "org.members.remove"
ORG_ROLES_VIEW: Final = "org.roles.view"
ORG_ROLES_MANAGE: Final = "org.roles.manage"
BILLING_VIEW: Final = "billing.view"
BILLING_MANAGE: Final = "billing.manage"

# MappingProxyType, not a plain dict: the catalogue is a compile-time constant,
# and a module-level dict is one stray line away from being mutated at runtime by
# a product that "just needed one more permission" at import time.
PERMISSIONS: Final[Mapping[str, str]] = MappingProxyType(
    {
        ORG_VIEW: "View the organization",
        ORG_MANAGE: "Edit organization settings",
        ORG_DELETE: "Delete the organization",
        ORG_MEMBERS_VIEW: "View members",
        ORG_MEMBERS_INVITE: "Invite members",
        ORG_MEMBERS_REMOVE: "Remove members",
        ORG_ROLES_VIEW: "View roles",
        ORG_ROLES_MANAGE: "Create and edit roles",
        BILLING_VIEW: "View billing, subscription, and payment history",
        BILLING_MANAGE: "Manage the subscription: subscribe, change plan, cancel",
    }
)

ALL: Final[frozenset[str]] = frozenset(PERMISSIONS)

# The read-only subset, derived rather than restated, so a product that adds a
# `*.view` permission gets it in the Member role automatically instead of
# discovering the omission in production.
VIEW_PERMISSIONS: Final[frozenset[str]] = frozenset(
    permission for permission in PERMISSIONS if permission.endswith(".view")
)


def validate(permission: str) -> None:
    """Raise UnknownPermission unless the string is in the catalogue."""
    if permission not in PERMISSIONS:
        raise UnknownPermission(permission)


def validate_all(permissions: Iterable[str]) -> frozenset[str]:
    """Validate every permission and return the deduplicated set.

    Returns a set rather than None so callers cannot forget to deduplicate
    before writing RolePermission rows, which the unique constraint would then
    reject mid-transaction.
    """
    validated = frozenset(permissions)
    for permission in sorted(validated):
        validate(permission)
    return validated
