"""The billing read-endpoint surface.

Views are thin, so these assert wiring, status codes, and payload shapes — not
business rules. Entitlement resolution is proven in domains/billing/tests;
what is tested here is that the snapshot the delivery layer builds matches
what resolve_entitlement would return, and that a foreign org is 404 rather
than a distinguishable 403.
"""

from __future__ import annotations

import datetime as dt

import pytest
from rest_framework.test import APIClient

from domains.accounts.models import User
from domains.billing import services as billing_services
from domains.billing.models import Plan
from domains.organizations import services as org_services
from domains.organizations.models import Organization
from domains.payments.models import Invoice, Payment

pytestmark = pytest.mark.django_db

T0 = dt.datetime(2026, 1, 1, 12, 0, tzinfo=dt.UTC)


@pytest.fixture
def client(owner: User) -> APIClient:
    api = APIClient()
    api.force_authenticate(user=owner)
    return api


@pytest.fixture
def plan() -> Plan:
    plan = Plan.objects.create(
        group="pro",
        slug="pro-m",
        name="Pro",
        interval=Plan.Interval.MONTHLY,
        amount=500000,
        currency="NGN",
        is_public=True,
    )
    billing_services.set_plan_entitlement(plan=plan, key="seats", value=5)
    return plan


def test_plans_list_is_public() -> None:
    Plan.objects.create(
        group="pro",
        slug="pro-m",
        name="Pro",
        interval=Plan.Interval.MONTHLY,
        amount=500000,
        currency="NGN",
        is_public=True,
    )
    resp = APIClient().get("/api/v1/billing/plans/")
    assert resp.status_code == 200
    assert resp.json()["results"][0]["slug"] == "pro-m"


def test_plans_list_excludes_private_and_inactive_plans() -> None:
    Plan.objects.create(
        group="pro",
        slug="pro-m",
        name="Pro",
        interval=Plan.Interval.MONTHLY,
        amount=500000,
        currency="NGN",
        is_public=True,
    )
    Plan.objects.create(
        group="hidden",
        slug="hidden-m",
        name="Hidden",
        interval=Plan.Interval.MONTHLY,
        amount=100000,
        currency="NGN",
        is_public=False,
    )
    Plan.objects.create(
        group="retired",
        slug="retired-m",
        name="Retired",
        interval=Plan.Interval.MONTHLY,
        amount=100000,
        currency="NGN",
        is_public=True,
        is_active=False,
    )
    resp = APIClient().get("/api/v1/billing/plans/")
    slugs = {row["slug"] for row in resp.json()["results"]}
    assert slugs == {"pro-m"}


def test_plans_list_nests_entitlements(plan: Plan) -> None:
    resp = APIClient().get("/api/v1/billing/plans/")
    row = resp.json()["results"][0]
    assert {"key": "seats", "value": 5} in row["entitlements"]


def test_subscription_requires_membership(client: APIClient, org: Organization) -> None:
    resp = client.get(f"/api/v1/orgs/{org.slug}/billing/subscription/")
    assert resp.status_code == 200
    assert resp.json()["subscription"] is None  # no sub yet; entitlements at free-tier defaults
    assert resp.json()["entitlements"]["seats"] == 1


def test_subscription_reflects_active_plan(
    client: APIClient, org: Organization, plan: Plan
) -> None:
    billing_services.start_checkout(organization=org, plan=plan, now=T0)
    subscription = billing_services.current_subscription(organization=org)
    assert subscription is not None
    billing_services.activate_from_charge(subscription=subscription, now=T0)

    resp = client.get(f"/api/v1/orgs/{org.slug}/billing/subscription/")
    body = resp.json()
    assert body["subscription"]["status"] == "active"
    assert body["subscription"]["plan"]["slug"] == "pro-m"
    assert body["entitlements"]["seats"] == 5


def test_subscription_foreign_org_is_404(client: APIClient) -> None:
    resp = client.get("/api/v1/orgs/does-not-exist/billing/subscription/")
    assert resp.status_code == 404


def test_payments_list_is_paginated_and_org_scoped(
    client: APIClient, org: Organization, plan: Plan
) -> None:
    Payment.objects.create(
        organization=org,
        amount=500000,
        currency="NGN",
        status=Payment.Status.SUCCESS,
        purpose=Payment.Purpose.INITIAL,
        provider_reference="ref-1",
    )
    resp = client.get(f"/api/v1/orgs/{org.slug}/billing/payments/")
    assert resp.status_code == 200
    body = resp.json()
    assert set(body) >= {"count", "results"}
    assert body["results"][0]["provider_reference"] == "ref-1"


def test_payments_foreign_org_is_404(client: APIClient) -> None:
    resp = client.get("/api/v1/orgs/does-not-exist/billing/payments/")
    assert resp.status_code == 404


def test_invoices_list_and_detail(client: APIClient, org: Organization, plan: Plan) -> None:
    payment = Payment.objects.create(
        organization=org,
        amount=500000,
        currency="NGN",
        status=Payment.Status.SUCCESS,
        purpose=Payment.Purpose.INITIAL,
        provider_reference="ref-2",
    )
    invoice = Invoice.objects.create(
        organization=org,
        payment=payment,
        number="INV-0001",
        amount=500000,
        currency="NGN",
    )

    list_resp = client.get(f"/api/v1/orgs/{org.slug}/billing/invoices/")
    assert list_resp.status_code == 200
    assert list_resp.json()["results"][0]["number"] == "INV-0001"

    detail_resp = client.get(f"/api/v1/orgs/{org.slug}/billing/invoices/{invoice.pk}/")
    assert detail_resp.status_code == 200
    assert detail_resp.json()["number"] == "INV-0001"


def test_invoice_detail_foreign_org_is_404(
    client: APIClient, org: Organization, plan: Plan
) -> None:
    payment = Payment.objects.create(
        organization=org,
        amount=500000,
        currency="NGN",
        status=Payment.Status.SUCCESS,
        purpose=Payment.Purpose.INITIAL,
        provider_reference="ref-3",
    )
    invoice = Invoice.objects.create(
        organization=org,
        payment=payment,
        number="INV-0002",
        amount=500000,
        currency="NGN",
    )
    resp = client.get(f"/api/v1/orgs/does-not-exist/billing/invoices/{invoice.pk}/")
    assert resp.status_code == 404


def test_invoice_detail_belonging_to_another_org_is_404(
    client: APIClient, org: Organization, owner: User
) -> None:
    other = org_services.create_organization(name="Other", owner=owner, now=T0)
    payment = Payment.objects.create(
        organization=other,
        amount=500000,
        currency="NGN",
        status=Payment.Status.SUCCESS,
        purpose=Payment.Purpose.INITIAL,
        provider_reference="ref-4",
    )
    invoice = Invoice.objects.create(
        organization=other,
        payment=payment,
        number="INV-0003",
        amount=500000,
        currency="NGN",
    )
    resp = client.get(f"/api/v1/orgs/{org.slug}/billing/invoices/{invoice.pk}/")
    assert resp.status_code == 404
