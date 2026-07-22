"""Authorization adapters.

This module makes no authorization decisions. It resolves the organization from
the URL, asks domains.access.services, and translates the answer into HTTP. Every
rule it enforces is proven by a unit test in domains/access that never builds a
request.

The 404-versus-403 distinction is the one piece of judgement here, and it is a
delivery concern rather than a business rule: a 403 for an organization the
caller does not belong to would confirm that the organization exists, turning
slug guessing into tenant enumeration. So a caller who is not an active member
sees exactly what they would see for an organization that was never created.
"""

from __future__ import annotations

from typing import cast

from rest_framework.exceptions import NotFound
from rest_framework.permissions import BasePermission
from rest_framework.request import Request
from rest_framework.views import APIView

from domains.access import services as access_services
from domains.accounts.models import User
from domains.organizations.models import Membership, Organization

_ORG_ATTR = "_resolved_organization"

_NOT_FOUND = "Organization not found."


def get_organization(request: Request) -> Organization:
    """Return the organization HasOrgPermission already resolved for this request.

    Resolved once by the permission class and reused by the view, so a request
    never hits the database twice for the same row and a view can never
    accidentally look up a *different* organization than the one that was
    authorized.
    """
    organization = getattr(request, _ORG_ATTR, None)
    if organization is None:  # pragma: no cover - a routing/config mistake, not a path
        raise NotFound(_NOT_FOUND)
    return cast(Organization, organization)


def _resolve(request: Request, view: APIView, user: User) -> Organization:
    """Find the organization for this request, or 404.

    Non-membership and non-existence collapse to the same NotFound deliberately,
    with identical detail text, so the two responses are byte-identical.
    """
    slug = view.kwargs.get("slug")
    if not slug:  # pragma: no cover - a routing mistake, not a request path
        raise NotFound(_NOT_FOUND)

    organization = Organization.objects.filter(slug=slug).first()
    if organization is None:
        raise NotFound(_NOT_FOUND)

    # Only ACTIVE memberships count. An invitation that has not been accepted is
    # an offer, not access, so an invited user must still see the organization
    # as non-existent.
    membership_exists = organization.memberships.filter(
        user=user,
        status=Membership.Status.ACTIVE,
    ).exists()
    if not membership_exists:
        raise NotFound(_NOT_FOUND)

    setattr(request, _ORG_ATTR, organization)
    return organization


def HasOrgPermission(required_permission: str) -> type[BasePermission]:  # noqa: N802
    """Build a DRF permission class requiring one catalogue permission.

    A factory returning a *class*, not a configured instance, because DRF's
    APIView.get_permissions instantiates every entry in permission_classes — an
    instance placed there would be called, not used.
    """

    class _HasOrgPermission(BasePermission):
        permission = required_permission

        def has_permission(self, request: Request, view: APIView) -> bool:
            if not request.user or not request.user.is_authenticated:
                # False, not NotFound: DRF turns a denial for an unauthenticated
                # caller into a 401, which is what an expired cookie should get.
                # Raising NotFound here would tell the frontend to show "missing"
                # instead of "sign in again".
                return False

            user = cast(User, request.user)
            organization = _resolve(request, view, user)
            return access_services.has_permission(
                user=user,
                organization=organization,
                permission=self.permission,
            )

    _HasOrgPermission.__name__ = f"HasOrgPermission_{required_permission}"
    return _HasOrgPermission
