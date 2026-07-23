"""Answering "may this user do this here?".

Every authorization decision in the product resolves through these two
functions. The DRF permission class in api/v1/permissions.py is a thin adapter
over has_permission and makes no decision of its own, which is what lets the
rules be proven without an HTTP request.

Permissions are always resolved fresh from the database rather than cached on
the user, so revoking a role takes effect on the next request rather than on the
next login.
"""

from __future__ import annotations

from django.contrib.auth.models import AnonymousUser

from domains.access import catalogue
from domains.accounts.models import User
from domains.organizations.models import Membership, Organization, RolePermission

UserLike = User | AnonymousUser


def resolve_permissions(
    *,
    user: UserLike,
    organization: Organization,
) -> frozenset[str]:
    """Return every permission this user holds in this organization.

    A non-member and an invited-but-not-yet-active member both resolve to the
    empty set. Treating an unaccepted invitation as access would make an invite a
    back door into the organization it was only offering.
    """
    if not user.is_authenticated:
        return frozenset()

    membership = (
        Membership.objects.filter(
            user=user,
            organization=organization,
            status=Membership.Status.ACTIVE,
        )
        .only("id", "role_id")
        .first()
    )
    if membership is None:
        return frozenset()

    return frozenset(
        RolePermission.objects.filter(role_id=membership.role_id).values_list(
            "permission", flat=True
        )
    )


def is_active_member(*, user: UserLike, organization: Organization) -> bool:
    """Whether this user is an ACTIVE member of this organization.

    The delivery layer needs this signal — distinct from has_permission — to
    tell a member holding zero permissions (403) apart from someone who is not
    a member at all (404). An empty permission set cannot make that
    distinction on its own, so the membership predicate itself must be
    reusable rather than re-derived at the boundary.

    An unaccepted invitation does not count, for the same reason it grants no
    permissions in resolve_permissions: an invite is an offer, not access.
    """
    if not user.is_authenticated:
        return False

    return Membership.objects.filter(
        user=user,
        organization=organization,
        status=Membership.Status.ACTIVE,
    ).exists()


def has_permission(
    *,
    user: UserLike,
    organization: Organization,
    permission: str,
) -> bool:
    """Whether this user holds this permission in this organization.

    The permission string is validated first, so a misspelt check site raises
    UnknownPermission instead of quietly denying everyone forever — a denial that
    looks exactly like a working permission check.
    """
    catalogue.validate(permission)
    return permission in resolve_permissions(user=user, organization=organization)
