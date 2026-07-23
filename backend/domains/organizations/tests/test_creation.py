"""Organization creation and system-role seeding."""

import datetime as dt

import pytest

from domains.access import catalogue
from domains.accounts.models import User
from domains.organizations import services
from domains.organizations.models import Membership, Organization, Role, RolePermission

pytestmark = pytest.mark.django_db

T0 = dt.datetime(2026, 1, 1, 12, 0, tzinfo=dt.UTC)


@pytest.fixture
def owner() -> User:
    return User.objects.create_user(email="owner@example.com", password="pw-12345")


def _permissions(organization: Organization, role_name: str) -> set[str]:
    role = Role.objects.get(organization=organization, name=role_name)
    return set(RolePermission.objects.filter(role=role).values_list("permission", flat=True))


def test_creation_slugifies_the_name(owner: User) -> None:
    org = services.create_organization(name="Acme Widgets, Inc.", owner=owner, now=T0)
    assert org.slug == "acme-widgets-inc"
    assert org.created_at == T0


def test_a_colliding_name_gets_a_distinct_slug(owner: User) -> None:
    first = services.create_organization(name="Acme", owner=owner, now=T0)
    second = User.objects.create_user(email="two@example.com", password="pw-12345")
    other = services.create_organization(name="Acme", owner=second, now=T0)

    assert first.slug == "acme"
    assert other.slug == "acme-2", "slugs are URL identity; they cannot collide"


def test_an_unsluggable_name_still_produces_a_slug(owner: User) -> None:
    org = services.create_organization(name="日本語", owner=owner, now=T0)
    assert org.slug, "a slug is mandatory; it is the URL segment for every org endpoint"


def test_creation_seeds_exactly_three_system_roles(owner: User) -> None:
    org = services.create_organization(name="Acme", owner=owner, now=T0)
    roles = Role.objects.filter(organization=org)

    assert set(roles.values_list("name", flat=True)) == {"Owner", "Admin", "Member"}
    assert all(role.is_system for role in roles)


def test_owner_holds_every_catalogue_permission(owner: User) -> None:
    org = services.create_organization(name="Acme", owner=owner, now=T0)
    assert _permissions(org, services.OWNER) == set(catalogue.ALL)


def test_admin_holds_everything_except_deletion(owner: User) -> None:
    org = services.create_organization(name="Acme", owner=owner, now=T0)
    assert _permissions(org, services.ADMIN) == set(catalogue.ALL) - {catalogue.ORG_DELETE}


def test_member_holds_only_the_view_permissions(owner: User) -> None:
    org = services.create_organization(name="Acme", owner=owner, now=T0)
    assert _permissions(org, services.MEMBER) == set(catalogue.VIEW_PERMISSIONS)


def test_the_creator_becomes_an_active_owner(owner: User) -> None:
    org = services.create_organization(name="Acme", owner=owner, now=T0)
    membership = Membership.objects.get(organization=org, user=owner)

    assert membership.status == Membership.Status.ACTIVE
    assert membership.joined_at == T0
    assert membership.role.name == services.OWNER
