"""The billing write-endpoint surface: checkout, verify, change, cancel.

These are CSRF + cookie-authed endpoints (billing.manage), so every test here
drives `client_owner` — a genuinely login()-able session — rather than
force_authenticate, which never exercises the cookie/CSRF machinery these
views are wrapped in. The gateway is always the fake from
domains.payments.tests.conftest, patched at api.v1.billing.views.
get_payment_gateway, the exact seam the views call through.

Business rules (proration math, the trialing/incomplete state machine, the
last-owner rule) are proven in domains/billing and domains/payments; what is
tested here is wiring — that the right domain calls happen in the right
order, that domain refusals map to the coded HTTP envelope, and that verify
is genuinely idempotent end-to-end.
"""

from __future__ import annotations

import datetime as dt
from collections.abc import Iterator
from typing import Any
from unittest import mock

import pytest
from rest_framework.test import APIClient

from domains.accounts.models import User
from domains.billing import services as billing_services
from domains.billing.models import Plan, Subscription
from domains.notifications import catalogue as notification_catalogue
from domains.notifications import services as notification_services
from domains.notifications.models import Notification, NotificationDelivery
from domains.organizations.models import Organization
from domains.payments import services as payments_services
from domains.payments.models import Payment
from domains.payments.tests.conftest import FakePaymentGateway

pytestmark = pytest.mark.django_db

T0 = dt.datetime(2026, 1, 1, 12, 0, tzinfo=dt.UTC)


@pytest.fixture
def plan() -> Plan:
    return Plan.objects.create(
        group="pro",
        slug="pro-m",
        name="Pro",
        interval=Plan.Interval.MONTHLY,
        amount=500000,
        currency="NGN",
    )


@pytest.fixture
def premium_plan() -> Plan:
    return Plan.objects.create(
        group="premium",
        slug="premium-m",
        name="Premium",
        interval=Plan.Interval.MONTHLY,
        amount=900000,
        currency="NGN",
    )


@pytest.fixture
def trial_plan() -> Plan:
    return Plan.objects.create(
        group="trial",
        slug="trial-m",
        name="Trial",
        interval=Plan.Interval.MONTHLY,
        amount=500000,
        currency="NGN",
        trial_days=14,
    )


@pytest.fixture
def gateway() -> Iterator[FakePaymentGateway]:
    fake = FakePaymentGateway()
    with mock.patch("api.v1.billing.views.get_payment_gateway", return_value=fake):
        yield fake


def _checkout(client_owner: APIClient, org: Organization, plan_slug: str) -> Any:
    return client_owner.post(
        f"/api/v1/orgs/{org.slug}/billing/checkout/", {"plan_slug": plan_slug}, format="json"
    )


def _verify(client_owner: APIClient, org: Organization, reference: str) -> Any:
    return client_owner.get(f"/api/v1/orgs/{org.slug}/billing/verify/?reference={reference}")


def test_checkout_returns_authorization_url(
    client_owner: APIClient, org: Organization, plan: Plan, gateway: FakePaymentGateway
) -> None:
    resp = _checkout(client_owner, org, "pro-m")

    assert resp.status_code == 200
    body = resp.json()
    assert "authorization_url" in body
    assert "reference" in body
    assert Subscription.objects.filter(organization=org).exists()


def test_checkout_records_a_pending_payment_for_the_plan_amount(
    client_owner: APIClient, org: Organization, plan: Plan, gateway: FakePaymentGateway
) -> None:
    resp = _checkout(client_owner, org, "pro-m")
    reference = resp.json()["reference"]

    payment = Payment.objects.get(organization=org, provider_reference=reference)
    assert payment.status == Payment.Status.PENDING
    assert payment.amount == plan.amount


def test_checkout_uses_the_card_auth_amount_for_a_trial(
    client_owner: APIClient, org: Organization, trial_plan: Plan, gateway: FakePaymentGateway
) -> None:
    from django.conf import settings

    resp = _checkout(client_owner, org, "trial-m")
    reference = resp.json()["reference"]

    payment = Payment.objects.get(organization=org, provider_reference=reference)
    assert payment.amount == settings.BILLING_CARD_AUTH_AMOUNT
    assert Subscription.objects.get(organization=org).status == Subscription.Status.TRIALING


def test_checkout_twice_is_conflict(
    client_owner: APIClient, org: Organization, plan: Plan, gateway: FakePaymentGateway
) -> None:
    _checkout(client_owner, org, "pro-m")
    resp = _checkout(client_owner, org, "pro-m")

    assert resp.status_code == 409
    assert resp.json()["error"]["code"] == "already_subscribed"


def test_checkout_unknown_plan_is_404(
    client_owner: APIClient, org: Organization, gateway: FakePaymentGateway
) -> None:
    resp = _checkout(client_owner, org, "does-not-exist")
    assert resp.status_code == 404


def test_verify_activates(
    client_owner: APIClient, org: Organization, plan: Plan, gateway: FakePaymentGateway
) -> None:
    checkout = _checkout(client_owner, org, "pro-m")
    reference = checkout.json()["reference"]

    resp = _verify(client_owner, org, reference)

    assert resp.status_code == 200
    sub = Subscription.objects.get(organization=org)
    assert sub.status == Subscription.Status.ACTIVE
    assert sub.current_period_start is not None
    assert sub.current_period_end is not None


def test_verify_saves_the_authorization(
    client_owner: APIClient, org: Organization, plan: Plan, gateway: FakePaymentGateway
) -> None:
    checkout = _checkout(client_owner, org, "pro-m")
    reference = checkout.json()["reference"]

    _verify(client_owner, org, reference)

    saved = payments_services.default_payment_method(organization=org)
    assert saved is not None
    assert saved.last4 == "4242"


def test_verify_is_idempotent(
    client_owner: APIClient, org: Organization, plan: Plan, gateway: FakePaymentGateway
) -> None:
    """Calling verify twice must activate once and record exactly one payment."""
    checkout = _checkout(client_owner, org, "pro-m")
    reference = checkout.json()["reference"]

    first = _verify(client_owner, org, reference)
    sub_after_first = Subscription.objects.get(organization=org)
    activated_at = sub_after_first.updated_at

    second = _verify(client_owner, org, reference)
    sub_after_second = Subscription.objects.get(organization=org)

    assert first.status_code == second.status_code == 200
    assert sub_after_second.status == Subscription.Status.ACTIVE
    assert sub_after_second.updated_at == activated_at, "a second verify must not re-activate"
    assert Payment.objects.filter(provider_reference=reference).count() == 1


def test_verify_transitions_payment_to_success_with_paid_at(
    client_owner: APIClient, org: Organization, plan: Plan, gateway: FakePaymentGateway
) -> None:
    checkout = _checkout(client_owner, org, "pro-m")
    reference = checkout.json()["reference"]

    _verify(client_owner, org, reference)

    payment = Payment.objects.get(provider_reference=reference)
    assert payment.status == Payment.Status.SUCCESS
    assert payment.paid_at is not None


def test_verify_twice_keeps_payment_success_and_paid_at_stable(
    client_owner: APIClient, org: Organization, plan: Plan, gateway: FakePaymentGateway
) -> None:
    checkout = _checkout(client_owner, org, "pro-m")
    reference = checkout.json()["reference"]

    _verify(client_owner, org, reference)
    first_payment = Payment.objects.get(provider_reference=reference)

    _verify(client_owner, org, reference)
    second_payment = Payment.objects.get(provider_reference=reference)

    assert Payment.objects.filter(provider_reference=reference).count() == 1
    assert second_payment.status == Payment.Status.SUCCESS
    assert second_payment.paid_at == first_payment.paid_at


def test_verify_failed_charge_marks_payment_failed_and_leaves_subscription_incomplete(
    client_owner: APIClient, org: Organization, plan: Plan
) -> None:
    failing_gateway = FakePaymentGateway(succeed=False)
    with mock.patch("api.v1.billing.views.get_payment_gateway", return_value=failing_gateway):
        checkout = _checkout(client_owner, org, "pro-m")
        reference = checkout.json()["reference"]

        resp = _verify(client_owner, org, reference)

    assert resp.status_code == 200
    payment = Payment.objects.get(provider_reference=reference)
    assert payment.status == Payment.Status.FAILED
    assert payment.failure_reason == "declined"
    sub = Subscription.objects.get(organization=org)
    assert sub.status == Subscription.Status.INCOMPLETE


def test_verify_activation_notifies_through_the_pipeline_and_respects_preferences(
    client_owner: APIClient, org: Organization, owner: User, plan: Plan, gateway: FakePaymentGateway
) -> None:
    """The verify path must go through dispatch_event exactly like the webhook:
    a recipient who disabled billing->email gets no NotificationDelivery (so no
    raw, preference-bypassing email either) but still gets the in-app row."""
    notification_services.set_preference(
        recipient=owner,
        category=notification_catalogue.BILLING,
        channel=notification_catalogue.EMAIL,
        enabled=False,
    )

    checkout = _checkout(client_owner, org, "pro-m")
    reference = checkout.json()["reference"]

    resp = _verify(client_owner, org, reference)

    assert resp.status_code == 200
    assert Notification.objects.filter(
        recipient=owner, event_type=notification_catalogue.PAYMENT_RECEIVED
    ).exists(), "the in-app notification must still be created"
    assert not NotificationDelivery.objects.filter(recipient=owner).exists(), (
        "billing->email is disabled: no delivery row means no email, raw or otherwise"
    )


def test_verify_activation_shares_the_webhooks_dedup_key(
    client_owner: APIClient, org: Organization, owner: User, plan: Plan, gateway: FakePaymentGateway
) -> None:
    """Verify and the webhook must dedup against EACH OTHER, not just rely on
    the subscription's own INCOMPLETE guard: same subscription + provider
    reference must produce exactly one delivery even if both paths fire."""
    checkout = _checkout(client_owner, org, "pro-m")
    reference = checkout.json()["reference"]

    _verify(client_owner, org, reference)

    payment = Payment.objects.get(organization=org, provider_reference=reference)
    delivery = NotificationDelivery.objects.get(recipient=owner)
    assert delivery.dedup_key.endswith(f"{payment.subscription_id}:{payment.provider_reference}")


def test_verify_unknown_reference_is_404(
    client_owner: APIClient, org: Organization, gateway: FakePaymentGateway
) -> None:
    resp = _verify(client_owner, org, "no-such-reference")
    assert resp.status_code == 404


def test_verify_a_trial_auth_leaves_the_subscription_trialing(
    client_owner: APIClient, org: Organization, trial_plan: Plan, gateway: FakePaymentGateway
) -> None:
    checkout = _checkout(client_owner, org, "trial-m")
    reference = checkout.json()["reference"]

    resp = _verify(client_owner, org, reference)

    assert resp.status_code == 200
    sub = Subscription.objects.get(organization=org)
    assert sub.status == Subscription.Status.TRIALING
    assert sub.current_period_start is None, "a trial auth must not start a billing period"


def _subscribe_and_activate(
    client_owner: APIClient, org: Organization, plan_slug: str, gateway: FakePaymentGateway
) -> None:
    checkout = _checkout(client_owner, org, plan_slug)
    reference = checkout.json()["reference"]
    verify_resp = _verify(client_owner, org, reference)
    assert verify_resp.status_code == 200


def test_change_plan_charges_the_saved_authorization(
    client_owner: APIClient,
    org: Organization,
    plan: Plan,
    premium_plan: Plan,
    gateway: FakePaymentGateway,
) -> None:
    _subscribe_and_activate(client_owner, org, "pro-m", gateway)

    resp = client_owner.post(
        f"/api/v1/orgs/{org.slug}/billing/change/", {"plan_slug": "premium-m"}, format="json"
    )

    assert resp.status_code == 200
    sub = Subscription.objects.get(organization=org)
    assert sub.plan_id == premium_plan.pk
    charge_calls = [call for call in gateway.calls if call.name == "charge"]
    assert len(charge_calls) == 1
    assert charge_calls[0].kwargs["amount"] > 0
    assert Payment.objects.filter(organization=org, purpose=Payment.Purpose.PLAN_CHANGE).exists()


def test_change_plan_declined_charge_does_not_apply_the_upgrade(
    client_owner: APIClient,
    org: Organization,
    plan: Plan,
    premium_plan: Plan,
    gateway: FakePaymentGateway,
) -> None:
    _subscribe_and_activate(client_owner, org, "pro-m", gateway)

    with mock.patch(
        "api.v1.billing.views.get_payment_gateway",
        return_value=FakePaymentGateway(succeed=False),
    ):
        resp = client_owner.post(
            f"/api/v1/orgs/{org.slug}/billing/change/", {"plan_slug": "premium-m"}, format="json"
        )

    assert resp.status_code == 402
    assert resp.json()["error"]["code"] == "charge_failed"
    sub = Subscription.objects.get(organization=org)
    assert sub.plan_id == plan.pk, "the org must remain on its original plan"
    assert not Payment.objects.filter(
        organization=org, purpose=Payment.Purpose.PLAN_CHANGE, status=Payment.Status.SUCCESS
    ).exists()


def test_change_plan_same_plan_is_conflict(
    client_owner: APIClient, org: Organization, plan: Plan, gateway: FakePaymentGateway
) -> None:
    _subscribe_and_activate(client_owner, org, "pro-m", gateway)

    resp = client_owner.post(
        f"/api/v1/orgs/{org.slug}/billing/change/", {"plan_slug": "pro-m"}, format="json"
    )

    assert resp.status_code == 409
    assert resp.json()["error"]["code"] == "same_plan"


def test_change_plan_without_a_payment_method_is_conflict(
    client_owner: APIClient,
    org: Organization,
    plan: Plan,
    premium_plan: Plan,
    gateway: FakePaymentGateway,
) -> None:
    """An ACTIVE subscription that never went through verify has no saved card."""
    from django.utils import timezone

    now = timezone.now()
    subscription = billing_services.start_checkout(organization=org, plan=plan, now=now)
    billing_services.activate_from_charge(subscription=subscription, now=now)

    resp = client_owner.post(
        f"/api/v1/orgs/{org.slug}/billing/change/", {"plan_slug": "premium-m"}, format="json"
    )

    assert resp.status_code == 409
    assert resp.json()["error"]["code"] == "no_payment_method"


def test_change_plan_with_no_active_subscription_is_404(
    client_owner: APIClient, org: Organization, plan: Plan, gateway: FakePaymentGateway
) -> None:
    resp = client_owner.post(
        f"/api/v1/orgs/{org.slug}/billing/change/", {"plan_slug": "pro-m"}, format="json"
    )
    assert resp.status_code == 404
    assert resp.json()["error"]["code"] == "no_active_subscription"


def test_cancel_at_period_end_keeps_the_subscription_active(
    client_owner: APIClient, org: Organization, plan: Plan, gateway: FakePaymentGateway
) -> None:
    _subscribe_and_activate(client_owner, org, "pro-m", gateway)

    resp = client_owner.post(
        f"/api/v1/orgs/{org.slug}/billing/cancel/", {"at_period_end": True}, format="json"
    )

    assert resp.status_code == 200
    sub = Subscription.objects.get(organization=org)
    assert sub.status == Subscription.Status.ACTIVE
    assert sub.cancel_at_period_end is True


def test_cancel_immediately_ends_the_subscription(
    client_owner: APIClient, org: Organization, plan: Plan, gateway: FakePaymentGateway
) -> None:
    _subscribe_and_activate(client_owner, org, "pro-m", gateway)

    resp = client_owner.post(
        f"/api/v1/orgs/{org.slug}/billing/cancel/", {"at_period_end": False}, format="json"
    )

    assert resp.status_code == 200
    sub = Subscription.objects.get(organization=org)
    assert sub.status == Subscription.Status.CANCELED
    assert sub.canceled_at is not None


def test_cancel_with_no_active_subscription_is_404(
    client_owner: APIClient, org: Organization, gateway: FakePaymentGateway
) -> None:
    resp = client_owner.post(
        f"/api/v1/orgs/{org.slug}/billing/cancel/", {"at_period_end": False}, format="json"
    )
    assert resp.status_code == 404
    assert resp.json()["error"]["code"] == "no_active_subscription"
