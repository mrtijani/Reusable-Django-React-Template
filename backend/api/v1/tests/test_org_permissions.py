"""The 404-versus-403 rule and per-endpoint permission enforcement.

These are API tests because they assert HTTP mechanics the domain cannot see.
The permission *rules* themselves are proven in domains/access.

The parametrised matrix at the bottom is the point of this file: it asserts, for
every org-scoped endpoint, that the permission the view claims to require is the
one actually enforced, that a non-member sees 404 rather than 403, and that an
anonymous caller sees 401. A new endpoint added without an entry here is an
endpoint whose authorization nobody checked.
"""

from __future__ import annotations

import datetime as dt
import re
from collections.abc import Iterable, Sequence

import pytest
from django.urls import URLPattern, URLResolver
from rest_framework.test import APIClient

from api.v1.orgs import urls as orgs_urls
from domains.access import catalogue
from domains.accounts.models import User
from domains.organizations import services
from domains.organizations.models import Membership, Organization

pytestmark = pytest.mark.django_db

T0 = dt.datetime(2026, 1, 1, 12, 0, tzinfo=dt.UTC)


def _verified(email: str) -> User:
    user = User.objects.create_user(email=email, password="pw-supersecret-12345")
    user.is_active = True
    user.email_verified_at = T0
    user.save(update_fields=["is_active", "email_verified_at"])
    return user


def _member_holding(*, organization: Organization, email: str, permissions: Iterable[str]) -> User:
    """Add an active member whose custom role holds exactly these permissions."""
    user = _verified(email)
    role = services.create_role(
        organization=organization,
        name=f"role-for-{email}",
        permissions=permissions,
    )
    Membership.objects.create(
        user=user,
        organization=organization,
        role=role,
        status=Membership.Status.ACTIVE,
        joined_at=T0,
    )
    return user


@pytest.fixture
def owner() -> User:
    return _verified("owner@example.com")


@pytest.fixture
def org(owner: User) -> Organization:
    return services.create_organization(name="Acme", owner=owner, now=T0)


@pytest.fixture
def client() -> APIClient:
    return APIClient()


def test_a_foreign_organization_is_404_not_403(client: APIClient, org: Organization) -> None:
    """A 403 would confirm the organization exists and leak the slug namespace."""
    outsider = _verified("outsider@example.com")
    client.force_authenticate(user=outsider)

    response = client.get(f"/api/v1/orgs/{org.slug}/members/")

    assert response.status_code == 404


def test_a_nonexistent_organization_is_404(client: APIClient, owner: User) -> None:
    client.force_authenticate(user=owner)
    response = client.get("/api/v1/orgs/no-such-org/members/")
    assert response.status_code == 404


def test_the_two_404s_are_indistinguishable(client: APIClient, org: Organization) -> None:
    outsider = _verified("outsider@example.com")
    client.force_authenticate(user=outsider)

    foreign = client.get(f"/api/v1/orgs/{org.slug}/members/")
    missing = client.get("/api/v1/orgs/no-such-org/members/")

    assert foreign.status_code == missing.status_code == 404
    assert foreign.json() == missing.json()


def test_an_invited_member_is_also_404(client: APIClient, org: Organization) -> None:
    """An unaccepted invitation is not membership, so the org must stay hidden."""
    pending = _verified("pending@example.com")
    Membership.objects.create(
        user=pending,
        organization=org,
        role=services.system_role(organization=org, name=services.MEMBER),
        status=Membership.Status.INVITED,
    )
    client.force_authenticate(user=pending)

    response = client.get(f"/api/v1/orgs/{org.slug}/members/")

    assert response.status_code == 404


def test_a_member_lacking_the_permission_is_403(client: APIClient, org: Organization) -> None:
    member = _verified("member@example.com")
    Membership.objects.create(
        user=member,
        organization=org,
        role=services.system_role(organization=org, name=services.MEMBER),
        status=Membership.Status.ACTIVE,
        joined_at=T0,
    )
    client.force_authenticate(user=member)

    response = client.post(
        f"/api/v1/orgs/{org.slug}/members/invite/",
        {"email": "new@example.com", "role_id": 1},
        format="json",
    )

    assert response.status_code == 403


def test_a_member_holding_the_permission_is_allowed(
    client: APIClient, org: Organization, owner: User
) -> None:
    client.force_authenticate(user=owner)
    response = client.get(f"/api/v1/orgs/{org.slug}/members/")
    assert response.status_code == 200


def test_an_anonymous_request_is_401(client: APIClient, org: Organization) -> None:
    response = client.get(f"/api/v1/orgs/{org.slug}/members/")
    assert response.status_code == 401


def test_a_403_and_a_404_are_distinguishable(client: APIClient, org: Organization) -> None:
    """The two are deliberately different: only one of them leaks existence.

    A member who lacks a permission already knows the organization exists, so
    telling them why they were refused costs nothing. A stranger must not learn
    the same thing.
    """
    member = _member_holding(organization=org, email="reader@example.com", permissions=[])
    outsider = _verified("outsider@example.com")

    client.force_authenticate(user=member)
    refused = client.get(f"/api/v1/orgs/{org.slug}/members/")
    client.force_authenticate(user=outsider)
    hidden = client.get(f"/api/v1/orgs/{org.slug}/members/")

    assert refused.status_code == 403
    assert hidden.status_code == 404


# (method, path template, the permission the endpoint must require).
# `{slug}`, `{user_id}` and `{role_id}` are filled in per test.
ENDPOINTS: list[tuple[str, str, str]] = [
    ("get", "/api/v1/orgs/{slug}/", catalogue.ORG_VIEW),
    ("get", "/api/v1/orgs/{slug}/members/", catalogue.ORG_MEMBERS_VIEW),
    ("post", "/api/v1/orgs/{slug}/members/invite/", catalogue.ORG_MEMBERS_INVITE),
    ("delete", "/api/v1/orgs/{slug}/members/{user_id}/", catalogue.ORG_MEMBERS_REMOVE),
    ("put", "/api/v1/orgs/{slug}/members/{user_id}/role/", catalogue.ORG_ROLES_MANAGE),
    ("get", "/api/v1/orgs/{slug}/roles/", catalogue.ORG_ROLES_VIEW),
    ("post", "/api/v1/orgs/{slug}/roles/", catalogue.ORG_ROLES_MANAGE),
    ("put", "/api/v1/orgs/{slug}/roles/{role_id}/", catalogue.ORG_ROLES_MANAGE),
    ("delete", "/api/v1/orgs/{slug}/roles/{role_id}/", catalogue.ORG_ROLES_MANAGE),
    ("get", "/api/v1/orgs/{slug}/billing/subscription/", catalogue.BILLING_VIEW),
    ("get", "/api/v1/orgs/{slug}/billing/payments/", catalogue.BILLING_VIEW),
    ("get", "/api/v1/orgs/{slug}/billing/invoices/", catalogue.BILLING_VIEW),
    ("get", "/api/v1/orgs/{slug}/billing/invoices/{invoice_id}/", catalogue.BILLING_VIEW),
    ("post", "/api/v1/orgs/{slug}/billing/checkout/", catalogue.BILLING_MANAGE),
    ("get", "/api/v1/orgs/{slug}/billing/verify/", catalogue.BILLING_MANAGE),
    ("post", "/api/v1/orgs/{slug}/billing/change/", catalogue.BILLING_MANAGE),
    ("post", "/api/v1/orgs/{slug}/billing/cancel/", catalogue.BILLING_MANAGE),
]

IDS = [f"{method}-{path}" for method, path, _ in ENDPOINTS]


def _url(
    path: str, *, org: Organization, user_id: int, role_id: int, invoice_id: int = 999999
) -> str:
    return path.format(slug=org.slug, user_id=user_id, role_id=role_id, invoice_id=invoice_id)


@pytest.mark.parametrize(("method", "path", "required"), ENDPOINTS, ids=IDS)
def test_each_endpoint_refuses_a_member_missing_its_permission(
    client: APIClient, org: Organization, owner: User, method: str, path: str, required: str
) -> None:
    """Hold every permission except the one under test; the endpoint must refuse.

    Granting all-but-one rather than none is what makes this test specific: a
    view wired to the wrong (but still plausible) permission would pass a
    "grant nothing" test and fail this one.
    """
    member = _member_holding(
        organization=org,
        email="almost@example.com",
        permissions=catalogue.ALL - {required},
    )
    client.force_authenticate(user=member)
    role = services.system_role(organization=org, name=services.MEMBER)

    response = getattr(client, method)(
        _url(path, org=org, user_id=owner.pk, role_id=role.pk), {}, format="json"
    )

    assert response.status_code == 403


@pytest.mark.parametrize(("method", "path", "required"), ENDPOINTS, ids=IDS)
def test_each_endpoint_hides_the_organization_from_a_non_member(
    client: APIClient, org: Organization, owner: User, method: str, path: str, required: str
) -> None:
    """404, never 403: a 403 here would let a stranger enumerate tenants."""
    outsider = _verified("outsider@example.com")
    client.force_authenticate(user=outsider)
    role = services.system_role(organization=org, name=services.MEMBER)

    response = getattr(client, method)(
        _url(path, org=org, user_id=owner.pk, role_id=role.pk), {}, format="json"
    )

    assert response.status_code == 404


@pytest.mark.parametrize(("method", "path", "required"), ENDPOINTS, ids=IDS)
def test_each_endpoint_refuses_an_anonymous_caller(
    client: APIClient, org: Organization, owner: User, method: str, path: str, required: str
) -> None:
    role = services.system_role(organization=org, name=services.MEMBER)

    response = getattr(client, method)(
        _url(path, org=org, user_id=owner.pk, role_id=role.pk), {}, format="json"
    )

    assert response.status_code == 401


def _route_to_path_template(route: str) -> str:
    """Turn a urls.py route like "<slug:slug>/members/<int:user_id>/" into the
    ENDPOINTS-style template "/api/v1/orgs/{slug}/members/{user_id}/"."""
    converted = re.sub(r"<[^:>]+:(\w+)>", r"{\1}", route)
    return f"/api/v1/orgs/{converted}"


def _leaf_routes(patterns: Sequence[object], prefix: str = "") -> set[str]:
    """Flatten urlpatterns into full route strings, descending into `include()`d
    resolvers (like org_urls.py's billing include) rather than stopping at the
    include's own pattern. That is what lets a route nested two includes deep
    still show up as a single, complete path here.
    """
    routes: set[str] = set()
    for pattern in patterns:
        if isinstance(pattern, URLResolver):
            routes |= _leaf_routes(pattern.url_patterns, prefix=f"{prefix}{pattern.pattern}")
        elif isinstance(pattern, URLPattern):
            routes.add(f"{prefix}{pattern.pattern}")
    return routes


def test_every_org_scoped_route_has_an_endpoints_matrix_entry() -> None:
    """Makes the docstring's claim true: a route added to orgs/urls.py (or to an
    org-scoped include, like billing's org_urls.py) without a matrix entry must
    fail here, not pass silently.

    Only org-scoped routes (those carrying the `<slug:slug>` segment) are in
    scope — `/`, `/permissions/` are not tenant-scoped and are covered by their
    own dedicated tests above.
    """
    org_scoped_routes = {
        _route_to_path_template(route)
        for route in _leaf_routes(orgs_urls.urlpatterns)
        if "<slug:slug>" in route
    }
    matrix_paths = {path for _, path, _ in ENDPOINTS}

    missing = org_scoped_routes - matrix_paths
    assert not missing, f"routes with no ENDPOINTS entry: {missing}"


def test_the_catalogue_endpoint_requires_authentication(client: APIClient) -> None:
    assert client.get("/api/v1/orgs/permissions/").status_code == 401


def test_the_organization_list_requires_authentication(client: APIClient) -> None:
    assert client.get("/api/v1/orgs/").status_code == 401


def test_unsafe_org_requests_require_a_csrf_token(org: Organization, owner: User) -> None:
    """Cookie authentication makes CSRF protection mandatory, not optional.

    The access token travels in an httpOnly cookie, which the browser attaches
    to cross-site requests too. Without csrf_protect on these views, any page
    could make an authenticated caller delete their own organization's members.
    """
    strict = APIClient(enforce_csrf_checks=True)
    strict.force_authenticate(user=owner)

    response = strict.post("/api/v1/orgs/", {"name": "New Co"}, format="json")

    assert response.status_code == 403


UNSAFE_ENDPOINTS = [
    (method, path, required) for method, path, required in ENDPOINTS if method != "get"
]
UNSAFE_IDS = [f"{method}-{path}" for method, path, _ in UNSAFE_ENDPOINTS]


@pytest.mark.parametrize(("method", "path", "required"), UNSAFE_ENDPOINTS, ids=UNSAFE_IDS)
def test_each_unsafe_org_scoped_endpoint_requires_a_csrf_token(
    org: Organization, owner: User, method: str, path: str, required: str
) -> None:
    """The single-route CSRF regression guard above proves the mechanism works;
    this proves every unsafe org-scoped view actually inherits it. A view added
    on plain APIView/GenericAPIView instead of the Csrf-protected base classes
    would pass every other test in this file and only fail here.

    `enforce_csrf_checks=True` is what makes Django's CSRF middleware actually
    run in tests — APIClient disables it by default.
    """
    strict = APIClient(enforce_csrf_checks=True)
    strict.force_authenticate(user=owner)
    role = services.system_role(organization=org, name=services.MEMBER)

    response = getattr(strict, method)(
        _url(path, org=org, user_id=owner.pk, role_id=role.pk), {}, format="json"
    )

    assert response.status_code == 403
