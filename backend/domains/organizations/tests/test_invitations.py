"""Invitation issue, acceptance, and revocation."""

import datetime as dt
from unittest import mock

import pytest
from django.db import IntegrityError, connection
from django.test.utils import CaptureQueriesContext

from domains.accounts.models import User
from domains.accounts.tests.conftest import FakeEmailSender
from domains.organizations import services
from domains.organizations.errors import InvalidInvitation
from domains.organizations.models import Invitation, Membership, Organization, Role

from .conftest import T0

pytestmark = pytest.mark.django_db

INVITE_URL = "https://app.example.com/invitations/accept"


def _invite(
    org: Organization,
    owner: User,
    sender: FakeEmailSender,
    email: str = "invitee@example.com",
    now: dt.datetime = T0,
) -> Invitation:
    return services.invite_member(
        organization=org,
        email=email,
        role=services.system_role(organization=org, name=services.MEMBER),
        invited_by=owner,
        send_email=sender,
        now=now,
        invite_url=INVITE_URL,
    )


def _token_from(body: str) -> str:
    return body.split(INVITE_URL + "?token=")[1].split()[0]


def test_invitation_emails_a_link(org: Organization, owner: User) -> None:
    sender = FakeEmailSender()
    _invite(org, owner, sender)
    assert sender.last.to == "invitee@example.com"
    assert INVITE_URL in sender.last.body


def test_the_emailed_token_is_not_the_stored_token(org: Organization, owner: User) -> None:
    sender = FakeEmailSender()
    invitation = _invite(org, owner, sender)
    assert invitation.token_hash not in sender.last.body


def test_the_email_is_normalised(org: Organization, owner: User) -> None:
    sender = FakeEmailSender()
    invitation = _invite(org, owner, sender, email="  Invitee@Example.COM ")
    assert invitation.email == "invitee@example.com"


def test_an_existing_user_gets_an_invited_membership(org: Organization, owner: User) -> None:
    user = User.objects.create_user(email="invitee@example.com", password="pw-12345")
    sender = FakeEmailSender()

    _invite(org, owner, sender)

    membership = Membership.objects.get(organization=org, user=user)
    assert membership.status == Membership.Status.INVITED
    assert membership.joined_at is None


def test_an_unknown_email_gets_no_membership_yet(org: Organization, owner: User) -> None:
    sender = FakeEmailSender()
    _invite(org, owner, sender)
    assert Membership.objects.filter(organization=org).count() == 1, "only the owner"


def test_inviting_an_active_member_is_refused(org: Organization, owner: User) -> None:
    sender = FakeEmailSender()
    with pytest.raises(services.AlreadyAMember):
        _invite(org, owner, sender, email="owner@example.com")


def test_acceptance_creates_an_active_membership(org: Organization, owner: User) -> None:
    sender = FakeEmailSender()
    _invite(org, owner, sender)
    raw = _token_from(sender.last.body)
    user = User.objects.create_user(email="invitee@example.com", password="pw-12345")

    membership = services.accept_invitation(raw_token=raw, user=user, now=T0)

    assert membership.status == Membership.Status.ACTIVE
    assert membership.joined_at == T0
    assert membership.role.name == services.MEMBER


def test_acceptance_upgrades_an_existing_invited_membership(org: Organization, owner: User) -> None:
    user = User.objects.create_user(email="invitee@example.com", password="pw-12345")
    sender = FakeEmailSender()
    _invite(org, owner, sender)
    raw = _token_from(sender.last.body)

    services.accept_invitation(raw_token=raw, user=user, now=T0)

    assert Membership.objects.filter(organization=org, user=user).count() == 1
    assert Membership.objects.get(organization=org, user=user).status == Membership.Status.ACTIVE


def test_an_invitation_is_single_use(org: Organization, owner: User) -> None:
    sender = FakeEmailSender()
    _invite(org, owner, sender)
    raw = _token_from(sender.last.body)
    user = User.objects.create_user(email="invitee@example.com", password="pw-12345")
    services.accept_invitation(raw_token=raw, user=user, now=T0)

    with pytest.raises(InvalidInvitation):
        services.accept_invitation(raw_token=raw, user=user, now=T0)


def test_an_invitation_expires(org: Organization, owner: User) -> None:
    sender = FakeEmailSender()
    _invite(org, owner, sender)
    raw = _token_from(sender.last.body)
    user = User.objects.create_user(email="invitee@example.com", password="pw-12345")
    too_late = T0 + services.INVITATION_LIFETIME + dt.timedelta(seconds=1)

    with pytest.raises(InvalidInvitation):
        services.accept_invitation(raw_token=raw, user=user, now=too_late)


def test_an_invitation_cannot_be_claimed_by_a_different_address(
    org: Organization, owner: User
) -> None:
    """A leaked link must not become a membership for whoever found it."""
    sender = FakeEmailSender()
    _invite(org, owner, sender)
    raw = _token_from(sender.last.body)
    interloper = User.objects.create_user(email="other@example.com", password="pw-12345")

    with pytest.raises(InvalidInvitation):
        services.accept_invitation(raw_token=raw, user=interloper, now=T0)


def test_an_unknown_token_is_refused() -> None:
    user = User.objects.create_user(email="a@example.com", password="pw-12345")
    with pytest.raises(InvalidInvitation):
        services.accept_invitation(raw_token="not-a-real-token", user=user, now=T0)


def test_revocation_kills_the_link_and_the_pending_membership(
    org: Organization, owner: User
) -> None:
    user = User.objects.create_user(email="invitee@example.com", password="pw-12345")
    sender = FakeEmailSender()
    invitation = _invite(org, owner, sender)
    raw = _token_from(sender.last.body)

    services.revoke_invitation(invitation=invitation)

    assert not Membership.objects.filter(organization=org, user=user).exists()
    with pytest.raises(InvalidInvitation):
        services.accept_invitation(raw_token=raw, user=user, now=T0)


def test_accept_invitation_locks_the_row_for_update(org: Organization, owner: User) -> None:
    """accept_invitation() must guard its read-check-write with SELECT ... FOR UPDATE.

    Without the lock, two concurrent callers presenting the same raw token (a
    doubled submit, a retried click) could both pass the accepted_at check
    before either writes it, each creating a Membership from a token meant to
    be single-use. This asserts the real, checkable property the fix relies
    on: the lookup query issued by accept_invitation() is a locking read. A
    true concurrency race isn't reproducible with Django's single-threaded
    test client, so this is the closest verifiable proxy — the same pattern
    used for domains.accounts.tokens.consume and the last-owner rule.
    """
    sender = FakeEmailSender()
    _invite(org, owner, sender)
    raw = _token_from(sender.last.body)
    user = User.objects.create_user(email="invitee@example.com", password="pw-12345")

    with CaptureQueriesContext(connection) as ctx:
        services.accept_invitation(raw_token=raw, user=user, now=T0)

    lookup_queries = [q["sql"] for q in ctx.captured_queries if "token_hash" in q["sql"]]
    assert lookup_queries, "expected accept_invitation() to query on token_hash"
    assert any("FOR UPDATE" in sql.upper() for sql in lookup_queries), (
        "accept_invitation() must select the invitation row FOR UPDATE to make "
        "the read-check-write atomic under concurrency"
    )


def test_reinviting_a_pending_address_supersedes_the_earlier_token(
    org: Organization, owner: User
) -> None:
    """A "resend invitation" click must kill the earlier link, not add a second one.

    Without superseding, two independently-valid tokens exist for the same
    address, and revoking whichever row an admin can see leaves the other one
    accepted-able forever.
    """
    sender = FakeEmailSender()
    _invite(org, owner, sender)
    first_raw = _token_from(sender.last.body)

    _invite(org, owner, sender)
    second_raw = _token_from(sender.last.body)

    assert Invitation.objects.filter(organization=org, email="invitee@example.com").count() == 1, (
        "re-inviting a still-pending address must leave exactly one Invitation row"
    )

    user = User.objects.create_user(email="invitee@example.com", password="pw-12345")

    with pytest.raises(InvalidInvitation):
        services.accept_invitation(raw_token=first_raw, user=user, now=T0)

    membership = services.accept_invitation(raw_token=second_raw, user=user, now=T0)
    assert membership.status == Membership.Status.ACTIVE


def test_acceptance_matches_the_invited_email_case_insensitively(
    org: Organization, owner: User
) -> None:
    """`User.email` is stored lowercased and `Invitation.email` is normalised at
    creation, but nothing previously proved the two actually line up at
    acceptance time — a regression in either normalisation path would silently
    break acceptance for anyone invited with a mixed-case address."""
    sender = FakeEmailSender()
    _invite(org, owner, sender, email="Foo@Example.com")
    raw = _token_from(sender.last.body)
    user = User.objects.create_user(email="foo@example.com", password="pw-12345")

    membership = services.accept_invitation(raw_token=raw, user=user, now=T0)

    assert membership.status == Membership.Status.ACTIVE


def test_membership_upsert_race_does_not_leak_a_raw_integrity_error(
    org: Organization, owner: User
) -> None:
    """A genuine concurrency race on the (user, organization) upsert inside
    invite_member must be absorbed, not surfaced as a raw IntegrityError — the
    same "catch and update in place" handling Task 12 gave the slug race.

    A real race is not reproducible with Django's single-threaded test client,
    so `update_or_create` is forced to raise the exact error a losing writer
    would see, and this asserts invite_member survives it and the membership
    still ends up in the state the invite intended.
    """
    user = User.objects.create_user(email="invitee@example.com", password="pw-12345")
    sender = FakeEmailSender()
    admin_role = services.system_role(organization=org, name=services.ADMIN)

    # Stands in for the other transaction that already committed by the time
    # ours tried to insert: its row already exists, which is exactly what turns
    # a concurrent update_or_create() insert into a unique-constraint violation.
    Membership.objects.create(
        organization=org, user=user, role=admin_role, status=Membership.Status.INVITED
    )

    with mock.patch(
        "domains.organizations.services.Membership.objects.update_or_create",
        side_effect=IntegrityError("duplicate key value violates unique constraint"),
    ):
        _invite(org, owner, sender)

    membership = Membership.objects.get(organization=org, user=user)
    assert membership.status == Membership.Status.INVITED
    assert membership.role.name == services.MEMBER, (
        "invite_member's except-branch must update the winning row to this invite's "
        "role rather than leaving whatever role the race's winner had"
    )


def test_the_invited_role_must_belong_to_the_organization(org: Organization, owner: User) -> None:
    other_owner = User.objects.create_user(email="x@example.com", password="pw-12345")
    other = services.create_organization(name="Globex", owner=other_owner, now=T0)
    foreign_role: Role = services.system_role(organization=other, name=services.MEMBER)

    with pytest.raises(services.NotAMember):
        services.invite_member(
            organization=org,
            email="invitee@example.com",
            role=foreign_role,
            invited_by=owner,
            send_email=FakeEmailSender(),
            now=T0,
            invite_url=INVITE_URL,
        )
