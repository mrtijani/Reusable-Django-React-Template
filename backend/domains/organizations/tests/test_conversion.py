"""Converting invitations that were issued before the recipient had an account."""

import datetime as dt

import pytest
from django.contrib.auth import get_user_model

from domains.accounts.models import User as DomainUser
from domains.accounts.tests.conftest import FakeEmailSender
from domains.organizations import services
from domains.organizations.models import Membership, Organization

from .conftest import T0

pytestmark = pytest.mark.django_db

User = get_user_model()

INVITE_URL = "https://app.example.com/invitations/accept"


def _invite(
    org: Organization,
    owner: DomainUser,
    email: str = "invitee@example.com",
    now: dt.datetime = T0,
) -> None:
    services.invite_member(
        organization=org,
        email=email,
        role=services.system_role(organization=org, name=services.MEMBER),
        invited_by=owner,
        send_email=FakeEmailSender(),
        now=now,
        invite_url=INVITE_URL,
    )


def test_no_invitations_converts_to_nothing() -> None:
    user = User.objects.create_user(email="solo@example.com", password="pw-12345")
    assert services.convert_pending_invitations(user=user, now=T0) == []


def test_a_pending_invitation_becomes_an_active_membership(
    org: Organization, owner: DomainUser
) -> None:
    _invite(org, owner)
    user = User.objects.create_user(email="invitee@example.com", password="pw-12345")

    memberships = services.convert_pending_invitations(user=user, now=T0)

    assert len(memberships) == 1
    assert memberships[0].organization == org
    assert memberships[0].status == Membership.Status.ACTIVE
    assert memberships[0].joined_at == T0


def test_conversion_does_not_require_the_raw_token(org: Organization, owner: DomainUser) -> None:
    """Registering with the invited address *is* the proof of control — the
    verification email that follows goes to that same address."""
    _invite(org, owner)
    user = User.objects.create_user(email="invitee@example.com", password="pw-12345")

    services.convert_pending_invitations(user=user, now=T0)

    assert Membership.objects.filter(organization=org, user=user).exists()


def test_invitations_from_several_organizations_all_convert(
    org: Organization, owner: DomainUser
) -> None:
    second_owner = User.objects.create_user(email="x@example.com", password="pw-12345")
    second = services.create_organization(name="Globex", owner=second_owner, now=T0)
    _invite(org, owner)
    _invite(second, second_owner)

    user = User.objects.create_user(email="invitee@example.com", password="pw-12345")
    memberships = services.convert_pending_invitations(user=user, now=T0)

    assert {m.organization_id for m in memberships} == {org.pk, second.pk}


def test_an_expired_invitation_does_not_convert(org: Organization, owner: DomainUser) -> None:
    _invite(org, owner)
    user = User.objects.create_user(email="invitee@example.com", password="pw-12345")
    too_late = T0 + services.INVITATION_LIFETIME + dt.timedelta(seconds=1)

    assert services.convert_pending_invitations(user=user, now=too_late) == []


def test_conversion_is_idempotent(org: Organization, owner: DomainUser) -> None:
    _invite(org, owner)
    user = User.objects.create_user(email="invitee@example.com", password="pw-12345")

    services.convert_pending_invitations(user=user, now=T0)
    assert services.convert_pending_invitations(user=user, now=T0) == []


def test_a_default_organization_name_is_derived_from_the_address() -> None:
    assert services.default_organization_name("ada@example.com") == "ada's organization"
