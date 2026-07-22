"""The last-owner rule.

An organization with no active Owner is unadministrable and unrecoverable
without database access, so the domain refuses to create one — regardless of
whether the caller is an API view, the Django admin, or a management command.
"""

import datetime as dt

import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext

from domains.accounts.models import User
from domains.organizations import services
from domains.organizations.errors import LastOwnerRemoval, NotAMember
from domains.organizations.models import Membership, Organization, Role

pytestmark = pytest.mark.django_db

T0 = dt.datetime(2026, 1, 1, 12, 0, tzinfo=dt.UTC)


@pytest.fixture
def owner() -> User:
    return User.objects.create_user(email="owner@example.com", password="pw-12345")


@pytest.fixture
def org(owner: User) -> Organization:
    return services.create_organization(name="Acme", owner=owner, now=T0)


def _join(org: Organization, email: str, role_name: str) -> User:
    user = User.objects.create_user(email=email, password="pw-12345")
    Membership.objects.create(
        user=user,
        organization=org,
        role=Role.objects.get(organization=org, name=role_name),
        status=Membership.Status.ACTIVE,
        joined_at=T0,
    )
    return user


def test_removing_the_only_owner_is_refused(org: Organization, owner: User) -> None:
    with pytest.raises(LastOwnerRemoval):
        services.remove_member(organization=org, user=owner)

    assert Membership.objects.filter(organization=org, user=owner).exists()


def test_demoting_the_only_owner_is_refused(org: Organization, owner: User) -> None:
    member_role = Role.objects.get(organization=org, name=services.MEMBER)
    with pytest.raises(LastOwnerRemoval):
        services.assign_role(organization=org, user=owner, role=member_role)

    assert Membership.objects.get(organization=org, user=owner).role.name == services.OWNER


def test_removing_one_of_two_owners_succeeds(org: Organization, owner: User) -> None:
    second = _join(org, "two@example.com", services.OWNER)

    services.remove_member(organization=org, user=owner)

    assert not Membership.objects.filter(organization=org, user=owner).exists()
    assert Membership.objects.filter(organization=org, user=second).exists()


def test_demoting_one_of_two_owners_succeeds(org: Organization, owner: User) -> None:
    _join(org, "two@example.com", services.OWNER)
    member_role = Role.objects.get(organization=org, name=services.MEMBER)

    services.assign_role(organization=org, user=owner, role=member_role)

    assert Membership.objects.get(organization=org, user=owner).role.name == services.MEMBER


def test_an_invited_owner_does_not_count_as_cover(org: Organization, owner: User) -> None:
    """A pending invite is not an administrator. Counting it would let the last
    real Owner leave and strand the organization."""
    invited = User.objects.create_user(email="pending@example.com", password="pw-12345")
    Membership.objects.create(
        user=invited,
        organization=org,
        role=Role.objects.get(organization=org, name=services.OWNER),
        status=Membership.Status.INVITED,
    )

    with pytest.raises(LastOwnerRemoval):
        services.remove_member(organization=org, user=owner)


def test_removing_a_non_owner_is_unaffected(org: Organization) -> None:
    member = _join(org, "member@example.com", services.MEMBER)
    services.remove_member(organization=org, user=member)
    assert not Membership.objects.filter(organization=org, user=member).exists()


def test_removing_a_non_member_raises(org: Organization) -> None:
    stranger = User.objects.create_user(email="nobody@example.com", password="pw-12345")
    with pytest.raises(NotAMember):
        services.remove_member(organization=org, user=stranger)


def test_promoting_a_member_to_owner_succeeds(org: Organization) -> None:
    member = _join(org, "member@example.com", services.MEMBER)
    owner_role = Role.objects.get(organization=org, name=services.OWNER)

    membership = services.assign_role(organization=org, user=member, role=owner_role)

    assert membership.role.name == services.OWNER


def test_last_owner_check_locks_the_owner_rows_for_update(org: Organization, owner: User) -> None:
    """The last-owner count must guard its read-check-write with SELECT ... FOR UPDATE.

    Without the lock, two concurrent transactions each removing or demoting a
    DIFFERENT one of the last two Owners could each read "1 other active
    Owner" under READ COMMITTED, both pass the check, and both commit —
    leaving zero Owners. A true concurrency race isn't reproducible with
    Django's single-threaded test client (each test runs in one transaction),
    so — as with `domains.accounts.tokens.consume` — this asserts the real,
    checkable property the fix relies on: the owner-counting query is a
    locking read.
    """
    second = _join(org, "two@example.com", services.OWNER)

    with CaptureQueriesContext(connection) as ctx:
        services.remove_member(organization=org, user=owner)

    assert not Membership.objects.filter(organization=org, user=owner).exists()
    assert Membership.objects.filter(organization=org, user=second).exists()

    owner_count_queries = [
        q["sql"]
        for q in ctx.captured_queries
        if "organizations_membership" in q["sql"] and "status" in q["sql"]
    ]
    assert owner_count_queries, "expected remove_member() to query active Owner memberships"
    assert any("FOR UPDATE" in sql.upper() for sql in owner_count_queries), (
        "the active-Owner lookup must SELECT ... FOR UPDATE to make the "
        "last-owner check-then-act atomic under concurrency"
    )
