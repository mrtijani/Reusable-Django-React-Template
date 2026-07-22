"""The org-scoped endpoint surface.

Views are thin, so these assert wiring, status codes, and payload shapes — not
business rules. The rules are proven in domains/organizations/tests. What is
tested here is that each domain refusal reaches the client as a distinguishable
coded envelope rather than a 500.
"""

from __future__ import annotations

import datetime as dt
from collections.abc import Iterator
from typing import cast
from unittest import mock

import pytest
from rest_framework.test import APIClient

from config.celery import app as celery_app
from domains.access import catalogue
from domains.accounts.models import User
from domains.organizations import services
from domains.organizations.models import Invitation, Membership, Organization, Role
from integrations.email.queued import _SEND_EMAIL_TASK_NAME

pytestmark = pytest.mark.django_db

T0 = dt.datetime(2026, 1, 1, 12, 0, tzinfo=dt.UTC)


def _verified(email: str) -> User:
    user = User.objects.create_user(email=email, password="pw-supersecret-12345")
    user.is_active = True
    user.email_verified_at = T0
    user.save(update_fields=["is_active", "email_verified_at"])
    return user


@pytest.fixture
def owner() -> User:
    return _verified("owner@example.com")


@pytest.fixture
def org(owner: User) -> Organization:
    return services.create_organization(name="Acme", owner=owner, now=T0)


@pytest.fixture
def client(owner: User) -> APIClient:
    api = APIClient()
    api.force_authenticate(user=owner)
    return api


@pytest.fixture
def outbox() -> Iterator[mock.MagicMock]:
    """Intercept the Celery enqueue, as api/v1/auth/tests/conftest.py does."""
    with mock.patch.dict(celery_app.tasks, {_SEND_EMAIL_TASK_NAME: mock.MagicMock()}):
        yield cast(mock.MagicMock, celery_app.tasks[_SEND_EMAIL_TASK_NAME])


def test_the_catalogue_is_listable(client: APIClient) -> None:
    response = client.get("/api/v1/orgs/permissions/")
    assert response.status_code == 200
    returned = {row["permission"] for row in response.json()["permissions"]}
    assert returned == set(catalogue.ALL)


def test_the_catalogue_is_a_wrapped_object_not_a_page(client: APIClient) -> None:
    """A fixed, code-declared vocabulary is not a queryset, so it is not paged.

    The frontend's role editor consumes this shape directly; paginating it would
    silently truncate the checkbox list the day the catalogue exceeds a page.
    """
    body = client.get("/api/v1/orgs/permissions/").json()

    assert set(body) == {"permissions"}
    assert isinstance(body["permissions"], list)
    assert all({"permission", "label"} == set(row) for row in body["permissions"])


def test_listing_returns_only_my_active_organizations(
    client: APIClient, org: Organization
) -> None:
    other_owner = _verified("x@example.com")
    services.create_organization(name="Globex", owner=other_owner, now=T0)

    response = client.get("/api/v1/orgs/")

    assert response.status_code == 200
    assert [row["slug"] for row in response.json()["results"]] == [org.slug]


def test_listing_excludes_organizations_i_am_only_invited_to(
    client: APIClient, org: Organization, owner: User
) -> None:
    other = services.create_organization(
        name="Globex", owner=_verified("x@example.com"), now=T0
    )
    Membership.objects.create(
        user=owner,
        organization=other,
        role=services.system_role(organization=other, name=services.MEMBER),
        status=Membership.Status.INVITED,
    )

    response = client.get("/api/v1/orgs/")

    assert [row["slug"] for row in response.json()["results"]] == [org.slug]


def test_creating_an_organization_makes_the_caller_owner(client: APIClient) -> None:
    response = client.post("/api/v1/orgs/", {"name": "New Co"}, format="json")

    assert response.status_code == 201
    assert response.json()["slug"] == "new-co"
    assert response.json()["permissions"] == sorted(catalogue.ALL)


def test_creating_an_organization_without_a_name_is_400(client: APIClient) -> None:
    response = client.post("/api/v1/orgs/", {}, format="json")

    assert response.status_code == 400
    assert response.json()["error"]["code"] == "validation_error"


def test_the_detail_endpoint_returns_my_permissions(
    client: APIClient, org: Organization
) -> None:
    response = client.get(f"/api/v1/orgs/{org.slug}/")

    assert response.status_code == 200
    assert response.json()["slug"] == org.slug
    assert response.json()["permissions"] == sorted(catalogue.ALL)


def test_members_are_listable(client: APIClient, org: Organization) -> None:
    response = client.get(f"/api/v1/orgs/{org.slug}/members/")
    assert response.status_code == 200
    assert response.json()["results"][0]["email"] == "owner@example.com"
    assert response.json()["results"][0]["role"]["name"] == services.OWNER


def test_inviting_a_member_returns_201(
    client: APIClient, org: Organization, outbox: mock.MagicMock
) -> None:
    role = services.system_role(organization=org, name=services.MEMBER)
    response = client.post(
        f"/api/v1/orgs/{org.slug}/members/invite/",
        {"email": "invitee@example.com", "role_id": role.pk},
        format="json",
    )

    assert response.status_code == 201
    assert response.json()["email"] == "invitee@example.com"
    assert Invitation.objects.filter(organization=org, email="invitee@example.com").exists()
    assert outbox.delay.call_count == 1


def test_inviting_with_a_foreign_role_is_404(
    client: APIClient, org: Organization, outbox: mock.MagicMock
) -> None:
    """A role id from another tenant must not be usable, and must not be
    confirmable either — hence 404 rather than 400."""
    other = services.create_organization(
        name="Globex", owner=_verified("x@example.com"), now=T0
    )
    foreign = services.system_role(organization=other, name=services.MEMBER)

    response = client.post(
        f"/api/v1/orgs/{org.slug}/members/invite/",
        {"email": "invitee@example.com", "role_id": foreign.pk},
        format="json",
    )

    assert response.status_code == 404
    assert outbox.delay.call_count == 0


def test_inviting_an_existing_member_is_409(
    client: APIClient, org: Organization, outbox: mock.MagicMock
) -> None:
    role = services.system_role(organization=org, name=services.MEMBER)

    response = client.post(
        f"/api/v1/orgs/{org.slug}/members/invite/",
        {"email": "owner@example.com", "role_id": role.pk},
        format="json",
    )

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "already_a_member"


def test_removing_the_last_owner_is_a_domain_error_not_a_crash(
    client: APIClient, org: Organization, owner: User
) -> None:
    response = client.delete(f"/api/v1/orgs/{org.slug}/members/{owner.pk}/")

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "last_owner_removal"


def test_a_member_can_be_removed(client: APIClient, org: Organization) -> None:
    member = _verified("member@example.com")
    Membership.objects.create(
        user=member,
        organization=org,
        role=services.system_role(organization=org, name=services.MEMBER),
        status=Membership.Status.ACTIVE,
        joined_at=T0,
    )

    response = client.delete(f"/api/v1/orgs/{org.slug}/members/{member.pk}/")

    assert response.status_code == 204
    assert not Membership.objects.filter(organization=org, user=member).exists()


def test_removing_someone_who_is_not_a_member_is_404(
    client: APIClient, org: Organization
) -> None:
    stranger = _verified("stranger@example.com")

    response = client.delete(f"/api/v1/orgs/{org.slug}/members/{stranger.pk}/")

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "not_a_member"


def test_a_role_can_be_assigned_to_a_member(client: APIClient, org: Organization) -> None:
    member = _verified("member@example.com")
    Membership.objects.create(
        user=member,
        organization=org,
        role=services.system_role(organization=org, name=services.MEMBER),
        status=Membership.Status.ACTIVE,
        joined_at=T0,
    )
    admin_role = services.system_role(organization=org, name=services.ADMIN)

    response = client.put(
        f"/api/v1/orgs/{org.slug}/members/{member.pk}/role/",
        {"role_id": admin_role.pk},
        format="json",
    )

    assert response.status_code == 200
    assert response.json()["role"]["name"] == services.ADMIN


def test_demoting_the_last_owner_is_409(
    client: APIClient, org: Organization, owner: User
) -> None:
    member_role = services.system_role(organization=org, name=services.MEMBER)

    response = client.put(
        f"/api/v1/orgs/{org.slug}/members/{owner.pk}/role/",
        {"role_id": member_role.pk},
        format="json",
    )

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "last_owner_removal"


def test_assigning_a_foreign_role_is_404(client: APIClient, org: Organization) -> None:
    member = _verified("member@example.com")
    Membership.objects.create(
        user=member,
        organization=org,
        role=services.system_role(organization=org, name=services.MEMBER),
        status=Membership.Status.ACTIVE,
        joined_at=T0,
    )
    other = services.create_organization(
        name="Globex", owner=_verified("x@example.com"), now=T0
    )
    foreign = services.system_role(organization=other, name=services.ADMIN)

    response = client.put(
        f"/api/v1/orgs/{org.slug}/members/{member.pk}/role/",
        {"role_id": foreign.pk},
        format="json",
    )

    assert response.status_code == 404


def test_roles_are_listable_with_their_permissions(
    client: APIClient, org: Organization
) -> None:
    response = client.get(f"/api/v1/orgs/{org.slug}/roles/")

    assert response.status_code == 200
    owner_row = next(r for r in response.json()["results"] if r["name"] == services.OWNER)
    assert set(owner_row["permissions"]) == set(catalogue.ALL)
    assert owner_row["is_system"] is True


def test_roles_from_other_organizations_are_not_listed(
    client: APIClient, org: Organization
) -> None:
    other = services.create_organization(
        name="Globex", owner=_verified("x@example.com"), now=T0
    )
    services.create_role(organization=other, name="Secret", permissions=[])

    response = client.get(f"/api/v1/orgs/{org.slug}/roles/")

    assert "Secret" not in {row["name"] for row in response.json()["results"]}


def test_a_custom_role_can_be_created(client: APIClient, org: Organization) -> None:
    response = client.post(
        f"/api/v1/orgs/{org.slug}/roles/",
        {"name": "Editor", "permissions": ["org.view"], "description": "Reads."},
        format="json",
    )

    assert response.status_code == 201
    assert response.json()["is_system"] is False
    assert response.json()["permissions"] == ["org.view"]


def test_creating_a_role_with_an_unknown_permission_is_400(
    client: APIClient, org: Organization
) -> None:
    response = client.post(
        f"/api/v1/orgs/{org.slug}/roles/",
        {"name": "Editor", "permissions": ["org.nope"]},
        format="json",
    )

    assert response.status_code == 400
    assert response.json()["error"]["code"] == "unknown_permission"
    assert not Role.objects.filter(organization=org, name="Editor").exists()


def test_a_custom_role_can_be_updated(client: APIClient, org: Organization) -> None:
    role = services.create_role(organization=org, name="Editor", permissions=["org.view"])

    response = client.put(
        f"/api/v1/orgs/{org.slug}/roles/{role.pk}/",
        {"permissions": ["org.roles.view"]},
        format="json",
    )

    assert response.status_code == 200
    assert response.json()["permissions"] == ["org.roles.view"]


def test_a_system_role_cannot_be_updated_over_http(
    client: APIClient, org: Organization
) -> None:
    role = services.system_role(organization=org, name=services.OWNER)

    response = client.put(
        f"/api/v1/orgs/{org.slug}/roles/{role.pk}/",
        {"permissions": ["org.view"]},
        format="json",
    )

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "system_role_immutable"


def test_a_custom_role_can_be_deleted(client: APIClient, org: Organization) -> None:
    role = services.create_role(organization=org, name="Editor", permissions=["org.view"])
    response = client.delete(f"/api/v1/orgs/{org.slug}/roles/{role.pk}/")
    assert response.status_code == 204
    assert not Role.objects.filter(pk=role.pk).exists()


def test_a_role_still_in_use_cannot_be_deleted(client: APIClient, org: Organization) -> None:
    role = services.create_role(organization=org, name="Editor", permissions=["org.view"])
    Membership.objects.create(
        user=_verified("member@example.com"),
        organization=org,
        role=role,
        status=Membership.Status.ACTIVE,
        joined_at=T0,
    )

    response = client.delete(f"/api/v1/orgs/{org.slug}/roles/{role.pk}/")

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "role_in_use"


def test_a_role_from_another_organization_is_404(
    client: APIClient, org: Organization
) -> None:
    other_owner = _verified("x@example.com")
    other = services.create_organization(name="Globex", owner=other_owner, now=T0)
    foreign = services.system_role(organization=other, name=services.MEMBER)

    response = client.delete(f"/api/v1/orgs/{org.slug}/roles/{foreign.pk}/")

    assert response.status_code == 404
    assert Role.objects.filter(pk=foreign.pk).exists()
