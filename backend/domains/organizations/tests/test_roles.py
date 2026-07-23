"""Custom role management, and the immutability of the seeded ones."""

import pytest
from django.db import IntegrityError, transaction

from domains.access import catalogue
from domains.accounts.models import User
from domains.organizations import services
from domains.organizations.errors import RoleInUse, SystemRoleImmutable
from domains.organizations.models import Membership, Organization, Role, RolePermission

from .conftest import T0

pytestmark = pytest.mark.django_db


def _permissions(role: Role) -> set[str]:
    return set(RolePermission.objects.filter(role=role).values_list("permission", flat=True))


def test_a_custom_role_is_created_with_its_permissions(org: Organization) -> None:
    role = services.create_role(
        organization=org,
        name="Editor",
        permissions=["org.view", "org.members.view"],
        description="Reads members.",
    )

    assert role.is_system is False
    assert _permissions(role) == {"org.view", "org.members.view"}


def test_a_role_cannot_hold_a_permission_that_does_not_exist(org: Organization) -> None:
    """Caught at write time, not at check time — a permission nothing checks is a
    permission that silently grants nothing forever."""
    with pytest.raises(catalogue.UnknownPermission):
        services.create_role(organization=org, name="Editor", permissions=["org.viewww"])

    assert not Role.objects.filter(organization=org, name="Editor").exists()


def test_setting_permissions_replaces_rather_than_adds(org: Organization) -> None:
    role = services.create_role(
        organization=org, name="Editor", permissions=["org.view", "org.members.view"]
    )

    services.set_role_permissions(role=role, permissions=["org.roles.view"])

    assert _permissions(role) == {"org.roles.view"}


def test_duplicate_permissions_are_deduplicated(org: Organization) -> None:
    role = services.create_role(
        organization=org, name="Editor", permissions=["org.view", "org.view"]
    )
    assert _permissions(role) == {"org.view"}


def test_a_system_role_cannot_have_its_permissions_changed(org: Organization) -> None:
    owner_role = services.system_role(organization=org, name=services.OWNER)
    with pytest.raises(SystemRoleImmutable):
        services.set_role_permissions(role=owner_role, permissions=["org.view"])

    assert _permissions(owner_role) == set(catalogue.ALL)


def test_a_system_role_cannot_be_deleted(org: Organization) -> None:
    member_role = services.system_role(organization=org, name=services.MEMBER)
    with pytest.raises(SystemRoleImmutable):
        services.delete_role(role=member_role)

    assert Role.objects.filter(pk=member_role.pk).exists()


def test_an_unused_custom_role_is_deletable(org: Organization) -> None:
    role = services.create_role(organization=org, name="Editor", permissions=["org.view"])
    services.delete_role(role=role)
    assert not Role.objects.filter(pk=role.pk).exists()


def test_a_role_still_held_by_a_member_is_not_deletable(org: Organization) -> None:
    role = services.create_role(organization=org, name="Editor", permissions=["org.view"])
    user = User.objects.create_user(email="e@example.com", password="pw-12345")
    Membership.objects.create(
        user=user, organization=org, role=role, status=Membership.Status.ACTIVE, joined_at=T0
    )

    with pytest.raises(RoleInUse):
        services.delete_role(role=role)


def test_role_names_are_unique_within_an_organization(org: Organization) -> None:
    services.create_role(organization=org, name="Editor", permissions=["org.view"])
    with pytest.raises(IntegrityError), transaction.atomic():
        services.create_role(organization=org, name="Editor", permissions=["org.view"])


def test_a_custom_role_may_be_assigned_to_a_member(org: Organization, owner: User) -> None:
    role = services.create_role(organization=org, name="Editor", permissions=["org.view"])
    user = User.objects.create_user(email="e@example.com", password="pw-12345")
    Membership.objects.create(
        user=user,
        organization=org,
        role=services.system_role(organization=org, name=services.MEMBER),
        status=Membership.Status.ACTIVE,
        joined_at=T0,
    )

    membership = services.assign_role(organization=org, user=user, role=role)

    assert membership.role == role
