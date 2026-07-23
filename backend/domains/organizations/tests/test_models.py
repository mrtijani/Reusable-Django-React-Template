"""The tenancy models' own invariants, independent of any workflow.

These assert the database constraints specifically, because a uniqueness rule
enforced only in Python is a rule that a management command, a data import, or a
second web worker can walk straight through.
"""

import datetime as dt

import pytest
from django.contrib.auth import get_user_model
from django.db import IntegrityError, transaction

from domains.organizations.models import (
    Invitation,
    Membership,
    Organization,
    Role,
    RolePermission,
)

pytestmark = pytest.mark.django_db

User = get_user_model()

T0 = dt.datetime(2026, 1, 1, 12, 0, tzinfo=dt.UTC)


@pytest.fixture
def org() -> Organization:
    return Organization.objects.create(name="Acme", slug="acme", created_at=T0)


@pytest.fixture
def role(org: Organization) -> Role:
    return Role.objects.create(organization=org, name="Owner", is_system=True)


def test_slug_is_unique_across_organizations(org: Organization) -> None:
    with pytest.raises(IntegrityError), transaction.atomic():
        Organization.objects.create(name="Acme Two", slug="acme", created_at=T0)


def test_role_name_is_unique_within_an_organization(org: Organization, role: Role) -> None:
    with pytest.raises(IntegrityError), transaction.atomic():
        Role.objects.create(organization=org, name="Owner")


def test_role_name_may_repeat_across_organizations(role: Role) -> None:
    other = Organization.objects.create(name="Globex", slug="globex", created_at=T0)
    Role.objects.create(organization=other, name="Owner", is_system=True)
    assert Role.objects.filter(name="Owner").count() == 2


def test_a_permission_is_granted_to_a_role_only_once(role: Role) -> None:
    RolePermission.objects.create(role=role, permission="org.view")
    with pytest.raises(IntegrityError), transaction.atomic():
        RolePermission.objects.create(role=role, permission="org.view")


def test_a_user_has_at_most_one_membership_per_organization(org: Organization, role: Role) -> None:
    user = User.objects.create_user(email="a@example.com", password="pw-12345")
    Membership.objects.create(user=user, organization=org, role=role)
    with pytest.raises(IntegrityError), transaction.atomic():
        Membership.objects.create(user=user, organization=org, role=role)


def test_membership_starts_invited_and_unjoined(org: Organization, role: Role) -> None:
    user = User.objects.create_user(email="b@example.com", password="pw-12345")
    membership = Membership.objects.create(user=user, organization=org, role=role)
    assert membership.status == Membership.Status.INVITED
    assert membership.joined_at is None, "joined_at records acceptance, not creation"


def test_invitation_token_hash_is_unique(org: Organization, role: Role) -> None:
    Invitation.objects.create(
        organization=org,
        email="c@example.com",
        role=role,
        token_hash="a" * 64,
        expires_at=T0,
    )
    with pytest.raises(IntegrityError), transaction.atomic():
        Invitation.objects.create(
            organization=org,
            email="d@example.com",
            role=role,
            token_hash="a" * 64,
            expires_at=T0,
        )


def test_invitation_survives_the_departure_of_its_inviter(org: Organization, role: Role) -> None:
    inviter = User.objects.create_user(email="boss@example.com", password="pw-12345")
    invitation = Invitation.objects.create(
        organization=org,
        email="e@example.com",
        role=role,
        token_hash="b" * 64,
        expires_at=T0,
        invited_by=inviter,
    )
    inviter.delete()
    invitation.refresh_from_db()
    assert invitation.invited_by is None, "deleting the inviter must not void the invite"
