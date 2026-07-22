"""Org-scoped delivery.

Views orchestrate: they resolve the organization the permission class already
authorized, call a domain service, and translate the result or the domain's
refusal into HTTP. There is no `if` here expressing a business rule — the
last-owner rule, system-role immutability, and permission validation all live in
domains/ and arrive as exceptions this layer renames into coded envelopes.

The email sender is wired here, at the delivery layer, and passed into the domain
service. That is the provider boundary: swapping the adapter never touches
domains/organizations. QueuedEmailSender is used rather than a direct sender, as
in api/v1/auth/views.py, so an unreachable mail provider cannot stall an invite.

Every unsafe method inherits a csrf_protect'd base — see api/v1/csrf.py. The
access token is a cookie, so that is not optional.
"""

from __future__ import annotations

from typing import cast

from django.conf import settings
from django.utils import timezone
from rest_framework import status
from rest_framework.exceptions import NotFound
from rest_framework.permissions import BasePermission, IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response

from api.v1.csrf import CsrfProtectedAPIView, CsrfProtectedGenericAPIView
from api.v1.permissions import HasOrgPermission, get_organization
from domains.access import catalogue
from domains.access import services as access_services
from domains.accounts.models import User
from domains.organizations import errors as org_errors
from domains.organizations import services as org_services
from domains.organizations.models import Membership, Organization, Role, RolePermission
from integrations.email.queued import QueuedEmailSender

from .exceptions import (
    AlreadyAMemberError,
    LastOwnerRemovalError,
    NotAMemberError,
    RoleInUseError,
    SystemRoleImmutableError,
    UnknownPermissionError,
)
from .serializers import (
    AssignRoleSerializer,
    CreateOrganizationSerializer,
    CreateRoleSerializer,
    InvitationSerializer,
    InviteMemberSerializer,
    MemberSerializer,
    OrganizationSerializer,
    PermissionSerializer,
    RoleSerializer,
    UpdateRoleSerializer,
)


def _role_payload(role: Role) -> dict[str, object]:
    return {
        "id": role.pk,
        "name": role.name,
        "description": role.description,
        "is_system": role.is_system,
        "permissions": sorted(
            RolePermission.objects.filter(role=role).values_list("permission", flat=True)
        ),
    }


def _org_payload(organization: Organization, user: User) -> dict[str, object]:
    """Serialise an organization together with the caller's own permissions.

    The permissions ride along because the frontend needs them to decide what to
    render, and a separate round trip per organization would make the list view
    N+1 requests. They are the *caller's*, resolved fresh — never a cached copy.
    """
    return {
        "id": organization.pk,
        "name": organization.name,
        "slug": organization.slug,
        "created_at": organization.created_at,
        "permissions": sorted(
            access_services.resolve_permissions(user=user, organization=organization)
        ),
    }


def _member_payload(membership: Membership) -> dict[str, object]:
    return {
        "user_id": membership.user_id,
        "email": membership.user.email,
        "status": membership.status,
        "joined_at": membership.joined_at,
        "role": _role_payload(membership.role),
    }


def _own_role(organization: Organization, role_id: int) -> Role:
    """Fetch a role, 404ing if it belongs to another organization.

    404 rather than 403 for the same reason a foreign organization is 404: a
    distinguishable response would confirm that some other tenant owns that id.
    """
    role = Role.objects.filter(organization=organization, pk=role_id).first()
    if role is None:
        raise NotFound("Role not found.")
    return role


def _caller(request: Request) -> User:
    """Narrow request.user to the concrete model the domain is typed against.

    Safe wherever it is called: every view here requires authentication, so an
    AnonymousUser has already been turned into a 401 by the permission layer.
    """
    return cast(User, request.user)


def _member_user(user_id: int) -> User:
    user = User.objects.filter(pk=user_id).first()
    if user is None:
        raise NotAMemberError
    return user


class PermissionCatalogueView(CsrfProtectedAPIView):
    """List the permissions a role may hold. Renders the role editor's checkboxes.

    Wrapped in an object rather than returned as a bare array, and deliberately
    not paginated: this is a fixed vocabulary declared in code, not a queryset,
    and a page-2 nobody fetches would silently hide permissions from the editor.
    """

    permission_classes = [IsAuthenticated]

    def get(self, request: Request) -> Response:
        rows = [
            {"permission": permission, "label": label}
            for permission, label in sorted(catalogue.PERMISSIONS.items())
        ]
        return Response({"permissions": PermissionSerializer(rows, many=True).data})


class OrganizationListCreateView(CsrfProtectedGenericAPIView):
    """The caller's organizations, and the creation of a new one.

    Not org-scoped: there is no slug yet, so HasOrgPermission does not apply.
    Anyone authenticated may create an organization — they become its Owner.
    """

    permission_classes = [IsAuthenticated]
    serializer_class = OrganizationSerializer

    def get(self, request: Request) -> Response:
        user = _caller(request)
        memberships = (
            Membership.objects.filter(user=user, status=Membership.Status.ACTIVE)
            .select_related("organization")
            .order_by("organization__name")
        )
        page = self.paginate_queryset(memberships)
        assert page is not None  # pagination is configured project-wide
        payload = [_org_payload(m.organization, user) for m in page]
        return self.get_paginated_response(OrganizationSerializer(payload, many=True).data)

    def post(self, request: Request) -> Response:
        form = CreateOrganizationSerializer(data=request.data)
        form.is_valid(raise_exception=True)

        user = _caller(request)
        organization = org_services.create_organization(
            name=form.validated_data["name"],
            owner=user,
            now=timezone.now(),
        )
        return Response(
            OrganizationSerializer(_org_payload(organization, user)).data,
            status=status.HTTP_201_CREATED,
        )


class OrganizationDetailView(CsrfProtectedAPIView):
    permission_classes = [HasOrgPermission(catalogue.ORG_VIEW)]

    def get(self, request: Request, slug: str) -> Response:
        organization = get_organization(request)
        return Response(
            OrganizationSerializer(_org_payload(organization, _caller(request))).data
        )


class MemberListView(CsrfProtectedGenericAPIView):
    permission_classes = [HasOrgPermission(catalogue.ORG_MEMBERS_VIEW)]
    serializer_class = MemberSerializer

    def get(self, request: Request, slug: str) -> Response:
        organization = get_organization(request)
        memberships = (
            Membership.objects.filter(organization=organization)
            .select_related("user", "role")
            .order_by("user__email")
        )
        page = self.paginate_queryset(memberships)
        assert page is not None  # pagination is configured project-wide
        payload = [_member_payload(m) for m in page]
        return self.get_paginated_response(MemberSerializer(payload, many=True).data)


class MemberInviteView(CsrfProtectedAPIView):
    permission_classes = [HasOrgPermission(catalogue.ORG_MEMBERS_INVITE)]

    def post(self, request: Request, slug: str) -> Response:
        organization = get_organization(request)
        form = InviteMemberSerializer(data=request.data)
        form.is_valid(raise_exception=True)
        role = _own_role(organization, form.validated_data["role_id"])

        try:
            invitation = org_services.invite_member(
                organization=organization,
                email=form.validated_data["email"],
                role=role,
                invited_by=_caller(request),
                send_email=QueuedEmailSender(),
                now=timezone.now(),
                invite_url=settings.INVITATION_URL,
            )
        except org_errors.AlreadyAMember as exc:
            raise AlreadyAMemberError from exc

        payload = {
            "id": invitation.pk,
            "email": invitation.email,
            "expires_at": invitation.expires_at,
            "role": _role_payload(role),
        }
        return Response(InvitationSerializer(payload).data, status=status.HTTP_201_CREATED)


class MemberRemoveView(CsrfProtectedAPIView):
    permission_classes = [HasOrgPermission(catalogue.ORG_MEMBERS_REMOVE)]

    def delete(self, request: Request, slug: str, user_id: int) -> Response:
        organization = get_organization(request)
        user = _member_user(user_id)

        try:
            org_services.remove_member(organization=organization, user=user)
        except org_errors.NotAMember as exc:
            raise NotAMemberError from exc
        except org_errors.LastOwnerRemoval as exc:
            raise LastOwnerRemovalError from exc

        return Response(status=status.HTTP_204_NO_CONTENT)


class MemberRoleView(CsrfProtectedAPIView):
    """Assign a role to a member.

    Gated on org.roles.manage rather than a members permission of its own:
    deciding what a role means and deciding who holds it are the same power, and
    splitting them would let someone without org.roles.manage grant themselves
    Owner by assignment instead of by editing.
    """

    permission_classes = [HasOrgPermission(catalogue.ORG_ROLES_MANAGE)]

    def put(self, request: Request, slug: str, user_id: int) -> Response:
        organization = get_organization(request)
        form = AssignRoleSerializer(data=request.data)
        form.is_valid(raise_exception=True)

        user = _member_user(user_id)
        role = _own_role(organization, form.validated_data["role_id"])

        try:
            membership = org_services.assign_role(
                organization=organization, user=user, role=role
            )
        except org_errors.NotAMember as exc:
            raise NotAMemberError from exc
        except org_errors.LastOwnerRemoval as exc:
            raise LastOwnerRemovalError from exc

        return Response(MemberSerializer(_member_payload(membership)).data)


class RoleListView(CsrfProtectedGenericAPIView):
    """Roles in this organization.

    Reading and writing need different permissions, so the requirement is chosen
    per method rather than per view. Overriding get_permissions is DRF's
    supported seam for that; the alternative — one permission covering both —
    would mean anyone who can see roles can also invent them.
    """

    serializer_class = RoleSerializer

    def get_permissions(self) -> list[BasePermission]:
        required = (
            catalogue.ORG_ROLES_MANAGE
            if self.request.method == "POST"
            else catalogue.ORG_ROLES_VIEW
        )
        return [HasOrgPermission(required)()]

    def get(self, request: Request, slug: str) -> Response:
        organization = get_organization(request)
        roles = Role.objects.filter(organization=organization).order_by("name")
        page = self.paginate_queryset(roles)
        assert page is not None  # pagination is configured project-wide
        payload = [_role_payload(role) for role in page]
        return self.get_paginated_response(RoleSerializer(payload, many=True).data)

    def post(self, request: Request, slug: str) -> Response:
        organization = get_organization(request)
        form = CreateRoleSerializer(data=request.data)
        form.is_valid(raise_exception=True)

        try:
            role = org_services.create_role(
                organization=organization,
                name=form.validated_data["name"],
                permissions=form.validated_data["permissions"],
                description=form.validated_data["description"],
            )
        except catalogue.UnknownPermission as exc:
            raise UnknownPermissionError from exc

        return Response(RoleSerializer(_role_payload(role)).data, status=status.HTTP_201_CREATED)


class RoleDetailView(CsrfProtectedAPIView):
    permission_classes = [HasOrgPermission(catalogue.ORG_ROLES_MANAGE)]

    def put(self, request: Request, slug: str, role_id: int) -> Response:
        organization = get_organization(request)
        role = _own_role(organization, role_id)
        form = UpdateRoleSerializer(data=request.data)
        form.is_valid(raise_exception=True)

        try:
            org_services.set_role_permissions(
                role=role, permissions=form.validated_data["permissions"]
            )
        except org_errors.SystemRoleImmutable as exc:
            raise SystemRoleImmutableError from exc
        except catalogue.UnknownPermission as exc:
            raise UnknownPermissionError from exc

        return Response(RoleSerializer(_role_payload(role)).data)

    def delete(self, request: Request, slug: str, role_id: int) -> Response:
        organization = get_organization(request)
        role = _own_role(organization, role_id)

        try:
            org_services.delete_role(role=role)
        except org_errors.SystemRoleImmutable as exc:
            raise SystemRoleImmutableError from exc
        except org_errors.RoleInUse as exc:
            raise RoleInUseError from exc

        return Response(status=status.HTTP_204_NO_CONTENT)
