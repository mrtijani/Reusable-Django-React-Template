"""/auth/me/ carries the session's organization context."""

from __future__ import annotations

import pytest
from rest_framework.test import APIClient

from domains.access import catalogue
from domains.organizations import services
from domains.organizations.models import Membership

from .conftest import T0, verified_user

pytestmark = pytest.mark.django_db


@pytest.fixture
def client() -> APIClient:
    return APIClient()


def test_me_lists_active_memberships(client: APIClient) -> None:
    owner = verified_user("owner@example.com")
    services.create_organization(name="Acme", owner=owner, now=T0)
    client.force_authenticate(user=owner)

    body = client.get("/api/v1/auth/me/").json()

    assert [m["slug"] for m in body["memberships"]] == ["acme"]
    assert body["active_organization"]["slug"] == "acme"


def test_me_resolves_permissions_for_the_active_organization(client: APIClient) -> None:
    owner = verified_user("owner@example.com")
    services.create_organization(name="Acme", owner=owner, now=T0)
    client.force_authenticate(user=owner)

    body = client.get("/api/v1/auth/me/").json()

    assert set(body["permissions"]) == set(catalogue.ALL), "an Owner holds everything"


def test_the_organization_parameter_rescopes_permissions(client: APIClient) -> None:
    user = verified_user("person@example.com")
    services.create_organization(name="Acme", owner=user, now=T0)

    other_owner = verified_user("boss@example.com")
    globex = services.create_organization(name="Globex", owner=other_owner, now=T0)
    member_role = globex.roles.get(name="Member")
    Membership.objects.create(
        user=user,
        organization=globex,
        role=member_role,
        status=Membership.Status.ACTIVE,
        joined_at=T0,
    )
    client.force_authenticate(user=user)

    acme = client.get("/api/v1/auth/me/?organization=acme").json()
    globex_body = client.get("/api/v1/auth/me/?organization=globex").json()

    assert acme["active_organization"]["slug"] == "acme"
    assert set(acme["permissions"]) == set(catalogue.ALL)
    assert globex_body["active_organization"]["slug"] == "globex"
    assert "org.delete" not in globex_body["permissions"], "a Member is not an Owner"


def test_an_organization_i_do_not_belong_to_is_not_found(client: APIClient) -> None:
    user = verified_user("person@example.com")
    services.create_organization(name="Acme", owner=user, now=T0)
    other_owner = verified_user("boss@example.com")
    services.create_organization(name="Globex", owner=other_owner, now=T0)
    client.force_authenticate(user=user)

    response = client.get("/api/v1/auth/me/?organization=globex")

    # 404, not 403 — consistent with HasOrgPermission (spec §3). A 403 would
    # confirm that an organization with this slug exists.
    assert response.status_code == 404


def test_a_user_with_no_organization_gets_nulls(client: APIClient) -> None:
    user = verified_user("solo@example.com")
    client.force_authenticate(user=user)

    body = client.get("/api/v1/auth/me/").json()

    assert body["memberships"] == []
    assert body["active_organization"] is None
    assert body["permissions"] == []


def test_an_invited_membership_is_not_active(client: APIClient) -> None:
    owner = verified_user("owner@example.com")
    org = services.create_organization(name="Acme", owner=owner, now=T0)
    invitee = verified_user("invitee@example.com")
    Membership.objects.create(
        user=invitee,
        organization=org,
        role=org.roles.get(name="Member"),
        status=Membership.Status.INVITED,
        joined_at=T0,
    )
    client.force_authenticate(user=invitee)

    body = client.get("/api/v1/auth/me/").json()

    assert body["memberships"] == [], "an unaccepted invitation is not membership"
    assert body["permissions"] == []
