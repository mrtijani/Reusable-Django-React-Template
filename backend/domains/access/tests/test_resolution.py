"""Permission resolution as a business rule, tested without an HTTP request.

Every authorization decision in the product funnels through these two functions,
so they are proven here rather than through a view.
"""

import datetime as dt

import pytest
from django.contrib.auth.models import AnonymousUser

from domains.access import catalogue, services
from domains.accounts.models import User
from domains.organizations.models import (
    Membership,
    Organization,
    Role,
    RolePermission,
)

pytestmark = pytest.mark.django_db

T0 = dt.datetime(2026, 1, 1, 12, 0, tzinfo=dt.UTC)


@pytest.fixture
def org() -> Organization:
    return Organization.objects.create(name="Acme", slug="acme", created_at=T0)


@pytest.fixture
def role(org: Organization) -> Role:
    role = Role.objects.create(organization=org, name="Editor")
    RolePermission.objects.create(role=role, permission="org.view")
    RolePermission.objects.create(role=role, permission="org.members.view")
    return role


def _user(email: str) -> User:
    return User.objects.create_user(email=email, password="pw-12345")


def test_an_active_member_resolves_to_their_role_permissions(org: Organization, role: Role) -> None:
    user = _user("a@example.com")
    Membership.objects.create(
        user=user, organization=org, role=role, status=Membership.Status.ACTIVE, joined_at=T0
    )

    assert services.resolve_permissions(user=user, organization=org) == {
        "org.view",
        "org.members.view",
    }


def test_a_non_member_resolves_to_nothing(org: Organization, role: Role) -> None:
    user = _user("outsider@example.com")
    assert services.resolve_permissions(user=user, organization=org) == frozenset()


def test_an_invited_member_resolves_to_nothing(org: Organization, role: Role) -> None:
    """An unaccepted invitation is not access. This is the rule that stops an
    invite from being a back door."""
    user = _user("pending@example.com")
    Membership.objects.create(
        user=user, organization=org, role=role, status=Membership.Status.INVITED
    )

    assert services.resolve_permissions(user=user, organization=org) == frozenset()


def test_an_anonymous_user_resolves_to_nothing(org: Organization) -> None:
    assert services.resolve_permissions(user=AnonymousUser(), organization=org) == frozenset()


def test_membership_in_one_organization_grants_nothing_in_another(
    org: Organization, role: Role
) -> None:
    other = Organization.objects.create(name="Globex", slug="globex", created_at=T0)
    user = _user("a@example.com")
    Membership.objects.create(
        user=user, organization=org, role=role, status=Membership.Status.ACTIVE, joined_at=T0
    )

    assert services.resolve_permissions(user=user, organization=other) == frozenset()


def test_a_role_with_no_grants_resolves_to_nothing(org: Organization) -> None:
    empty = Role.objects.create(organization=org, name="Ghost")
    user = _user("ghost@example.com")
    Membership.objects.create(
        user=user, organization=org, role=empty, status=Membership.Status.ACTIVE, joined_at=T0
    )

    assert services.resolve_permissions(user=user, organization=org) == frozenset()


def test_has_permission_is_true_for_a_held_permission(org: Organization, role: Role) -> None:
    user = _user("a@example.com")
    Membership.objects.create(
        user=user, organization=org, role=role, status=Membership.Status.ACTIVE, joined_at=T0
    )

    assert services.has_permission(user=user, organization=org, permission="org.view") is True


def test_has_permission_is_false_for_a_permission_not_held(org: Organization, role: Role) -> None:
    user = _user("a@example.com")
    Membership.objects.create(
        user=user, organization=org, role=role, status=Membership.Status.ACTIVE, joined_at=T0
    )

    assert services.has_permission(user=user, organization=org, permission="org.delete") is False


def test_checking_an_unknown_permission_is_a_programming_error(
    org: Organization, role: Role
) -> None:
    """A misspelt check site must be loud. Returning False would silently deny
    forever and look like a working permission."""
    user = _user("a@example.com")
    with pytest.raises(catalogue.UnknownPermission):
        services.has_permission(user=user, organization=org, permission="org.vieww")


def test_is_active_member_is_true_for_an_active_member(org: Organization, role: Role) -> None:
    user = _user("a@example.com")
    Membership.objects.create(
        user=user, organization=org, role=role, status=Membership.Status.ACTIVE, joined_at=T0
    )

    assert services.is_active_member(user=user, organization=org) is True


def test_is_active_member_is_false_for_an_invited_member(org: Organization, role: Role) -> None:
    """The exact distinction the delivery layer's 404-vs-403 split depends on:
    an unaccepted invitation must read the same as no membership at all."""
    user = _user("pending@example.com")
    Membership.objects.create(
        user=user, organization=org, role=role, status=Membership.Status.INVITED
    )

    assert services.is_active_member(user=user, organization=org) is False


def test_is_active_member_is_false_for_a_non_member(org: Organization) -> None:
    user = _user("outsider@example.com")
    assert services.is_active_member(user=user, organization=org) is False


def test_is_active_member_is_false_for_an_anonymous_user(org: Organization) -> None:
    assert services.is_active_member(user=AnonymousUser(), organization=org) is False
