"""Registration's tenancy side effects, asserted at the layer that composes them."""

import datetime as dt
from collections.abc import Iterator
from typing import cast
from unittest import mock

import pytest
from django.contrib.auth import get_user_model
from rest_framework.response import Response
from rest_framework.test import APIClient

from config.celery import app as celery_app
from domains.accounts.tests.conftest import FakeEmailSender
from domains.organizations import services
from domains.organizations.models import Invitation, Membership, Organization
from integrations.email.queued import _SEND_EMAIL_TASK_NAME

pytestmark = pytest.mark.django_db

User = get_user_model()


@pytest.fixture
def outbox() -> Iterator[mock.MagicMock]:
    """Intercept the Celery enqueue so tests can see whether it was ever called.

    Same pattern as api/v1/auth/tests/conftest.py: QueuedEmailSender resolves the
    task from Celery's registry by name at call time, so the registry entry is
    what has to be swapped, not a module-level symbol.
    """
    with mock.patch.dict(celery_app.tasks, {_SEND_EMAIL_TASK_NAME: mock.MagicMock()}):
        yield cast(mock.MagicMock, celery_app.tasks[_SEND_EMAIL_TASK_NAME])


# Invitations created here must still be live when the registration endpoint
# below calls it with the real clock (django.utils.timezone.now()), so this is
# derived from "now" rather than a fixed historical instant.
T0 = dt.datetime.now(dt.UTC)


@pytest.fixture
def client() -> APIClient:
    return APIClient()


def _register(
    client: APIClient, email: str = "new@example.com", organization_name: str = "Ada's Org"
) -> Response:
    return client.post(
        "/api/v1/auth/register/",
        {
            "email": email,
            "password": "pw-longenough-12345",
            "first_name": "Ada",
            "last_name": "Lovelace",
            "organization_name": organization_name,
        },
        format="json",
    )


def test_registration_creates_an_organization(client: APIClient) -> None:
    response = _register(client)

    assert response.status_code == 201
    user = User.objects.get(email="new@example.com")
    membership = Membership.objects.get(user=user)
    assert membership.status == Membership.Status.ACTIVE
    assert membership.role.name == services.OWNER


def test_the_organization_uses_the_name_provided_at_registration(client: APIClient) -> None:
    _register(client, email="ada@example.com", organization_name="Analytical Engines Ltd")
    assert Organization.objects.get().name == "Analytical Engines Ltd"


def test_two_registrants_with_the_same_organization_name_get_distinct_slugs(
    client: APIClient,
) -> None:
    _register(client, email="ada@example.com", organization_name="Acme")
    _register(client, email="other@example.com", organization_name="Acme")
    assert Organization.objects.count() == 2
    assert len(set(Organization.objects.values_list("slug", flat=True))) == 2


def test_a_failed_registration_creates_no_organization(client: APIClient) -> None:
    _register(client)
    before = Organization.objects.count()

    response = _register(client)

    assert response.status_code == 409
    assert Organization.objects.count() == before


def test_a_failure_creating_the_organization_rolls_back_the_new_user(
    client: APIClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The user and the organization are one atomic write.

    Without transaction.atomic() around the orchestration, register_user's write
    would already be committed by the time create_organization blows up, leaving
    a real, unverified, org-less user in the database that can never reach a
    single org-scoped endpoint. Proving the rollback means provoking exactly
    that failure and asserting the user row does not survive it either.
    """
    from api.v1.auth import registration as registration_module

    def _boom(*args: object, **kwargs: object) -> Organization:
        raise RuntimeError("simulated organization-creation failure")

    monkeypatch.setattr(registration_module.org_services, "create_organization", _boom)

    with pytest.raises(RuntimeError):
        _register(client, email="rollback@example.com")

    assert not User.objects.filter(email="rollback@example.com").exists()
    assert Organization.objects.count() == 0


def test_a_failure_creating_the_organization_queues_no_verification_email(
    client: APIClient, monkeypatch: pytest.MonkeyPatch, outbox: mock.MagicMock
) -> None:
    """A rolled-back registration must not have already queued a verification email.

    register_user calls send_email.send() while this module's outer
    transaction.atomic() is still open. With QueuedEmailSender that call is an
    immediate Celery broker publish (Task.delay()), not something Django defers
    on commit by itself — so without deferring the send, this failure would
    already have queued (and a worker could already have run) a "confirm your
    email" task pointing at a verification token for a user this rollback is
    about to delete.
    """
    from api.v1.auth import registration as registration_module

    def _boom(*args: object, **kwargs: object) -> Organization:
        raise RuntimeError("simulated organization-creation failure")

    monkeypatch.setattr(registration_module.org_services, "create_organization", _boom)

    with pytest.raises(RuntimeError):
        _register(client, email="no-email-on-rollback@example.com")

    outbox.delay.assert_not_called()


def test_registering_with_a_pending_invitation_joins_that_organization(
    client: APIClient,
) -> None:
    owner = User.objects.create_user(email="owner@example.com", password="pw-12345")
    org = services.create_organization(name="Acme", owner=owner, now=T0)
    services.invite_member(
        organization=org,
        email="invitee@example.com",
        role=services.system_role(organization=org, name=services.MEMBER),
        invited_by=owner,
        send_email=FakeEmailSender(),
        now=T0,
        invite_url="https://app.example.com/invitations/accept",
    )

    response = _register(client, email="invitee@example.com")

    assert response.status_code == 201
    user = User.objects.get(email="invitee@example.com")
    membership = Membership.objects.get(user=user)
    assert membership.organization == org
    assert membership.role.name == services.MEMBER


def test_an_invited_registrant_gets_no_organization_of_their_own(
    client: APIClient,
) -> None:
    """Otherwise every invited user starts with a stray empty tenant."""
    owner = User.objects.create_user(email="owner@example.com", password="pw-12345")
    org = services.create_organization(name="Acme", owner=owner, now=T0)
    services.invite_member(
        organization=org,
        email="invitee@example.com",
        role=services.system_role(organization=org, name=services.MEMBER),
        invited_by=owner,
        send_email=FakeEmailSender(),
        now=T0,
        invite_url="https://app.example.com/invitations/accept",
    )

    _register(client, email="invitee@example.com")

    assert Organization.objects.count() == 1
    assert Invitation.objects.get().accepted_at is not None
