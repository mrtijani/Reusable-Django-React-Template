"""Paystack webhook: signature verification, dedup, and dispatch.

The webhook is redundant with VerifyView by design — Paystack calls both a
synchronous redirect callback (verify) and this async webhook for the same
charge, and either may arrive first. These tests exercise the webhook path
directly and prove the SAME idempotency guarantee test_write_endpoints.py
proves for verify: a replayed delivery produces no second payment, no second
activation, and no second invoice.
"""

from __future__ import annotations

import hashlib
import hmac
import json

import pytest
from pytest_django.fixtures import SettingsWrapper
from rest_framework.response import Response
from rest_framework.test import APIClient

from domains.billing.models import Plan, Subscription
from domains.organizations.models import Organization
from domains.payments.models import Invoice, Payment, WebhookEvent

pytestmark = pytest.mark.django_db
SECRET = "sek_test"


def _post(payload: dict) -> Response:
    body = json.dumps(payload).encode()
    sig = hmac.new(SECRET.encode(), body, hashlib.sha512).hexdigest()
    return APIClient().post(
        "/api/v1/billing/webhook/paystack/",
        data=body,
        content_type="application/json",
        HTTP_X_PAYSTACK_SIGNATURE=sig,
    )


@pytest.fixture(autouse=True)
def _secret(settings: SettingsWrapper) -> None:
    settings.PAYSTACK_SECRET_KEY = SECRET
    settings.PAYMENT_GATEWAY_ADAPTER = "stub"


def test_bad_signature_rejected() -> None:
    body = json.dumps({"event": "charge.success", "data": {"id": 1}}).encode()
    resp = APIClient().post(
        "/api/v1/billing/webhook/paystack/",
        data=body,
        content_type="application/json",
        HTTP_X_PAYSTACK_SIGNATURE="deadbeef",
    )
    assert resp.status_code == 400
    assert resp.data["error"]["code"]
    assert WebhookEvent.objects.count() == 0
    assert Payment.objects.count() == 0
    assert Subscription.objects.count() == 0


def test_missing_signature_header_rejected() -> None:
    body = json.dumps({"event": "charge.success", "data": {"id": 1}}).encode()
    resp = APIClient().post(
        "/api/v1/billing/webhook/paystack/",
        data=body,
        content_type="application/json",
    )
    assert resp.status_code == 400
    assert resp.data["error"]["code"]
    assert WebhookEvent.objects.count() == 0
    assert Payment.objects.count() == 0
    assert Subscription.objects.count() == 0


@pytest.mark.parametrize("subscription_id", ["abc", "", None])
def test_charge_success_with_unresolvable_subscription_id_does_not_crash(
    org: Organization, subscription_id: str | None
) -> None:
    metadata = {} if subscription_id is None else {"subscription_id": subscription_id}
    payload = {
        "event": "charge.success",
        "data": {
            "id": 4242,
            "reference": "ref_garbage",
            "amount": 500000,
            "status": "success",
            "authorization": {"authorization_code": "AUTH"},
            "customer": {"customer_code": "CUS"},
            "metadata": metadata,
        },
    }

    resp = _post(payload)

    assert resp.status_code == 200
    assert WebhookEvent.objects.filter(provider="paystack", event_id="4242").count() == 1
    event = WebhookEvent.objects.get(provider="paystack", event_id="4242")
    assert event.processed_at is not None
    assert Payment.objects.filter(status=Payment.Status.SUCCESS).count() == 0
    assert not Subscription.objects.filter(status=Subscription.Status.ACTIVE).exists()


def test_charge_success_activates_and_is_idempotent(org: Organization) -> None:
    plan = Plan.objects.create(
        group="pro",
        slug="pro-m",
        name="Pro",
        interval=Plan.Interval.MONTHLY,
        amount=500000,
        currency="NGN",
    )
    sub = Subscription.objects.create(
        organization=org, plan=plan, status=Subscription.Status.INCOMPLETE
    )
    reference = f"sub_{sub.id}_init"
    payload = {
        "event": "charge.success",
        "data": {
            "id": 99,
            "reference": reference,
            "amount": 500000,
            "status": "success",
            "authorization": {
                "authorization_code": "AUTH",
                "last4": "4242",
                "card_type": "visa",
                "exp_month": "12",
                "exp_year": "2030",
            },
            "customer": {"customer_code": "CUS"},
            "metadata": {"subscription_id": sub.id},
        },
    }

    resp = _post(payload)
    assert resp.status_code == 200

    sub.refresh_from_db()
    assert sub.status == Subscription.Status.ACTIVE
    payment = Payment.objects.get(provider_reference=reference)
    assert payment.status == Payment.Status.SUCCESS
    assert Payment.objects.count() == 1
    assert Invoice.objects.count() == 1
    assert WebhookEvent.objects.filter(provider="paystack", event_id="99").count() == 1

    period_start_after_first = sub.current_period_start
    updated_at_after_first = sub.updated_at

    # Replay: same event, exact same signed body.
    resp2 = _post(payload)
    assert resp2.status_code == 200

    sub.refresh_from_db()
    assert sub.status == Subscription.Status.ACTIVE
    assert sub.current_period_start == period_start_after_first
    assert sub.updated_at == updated_at_after_first
    assert Payment.objects.count() == 1
    assert Invoice.objects.count() == 1
    assert WebhookEvent.objects.filter(provider="paystack", event_id="99").count() == 1


def test_unknown_event_type_is_stored_and_ignored(org: Organization) -> None:
    payload = {"event": "subscription.create", "data": {"id": 555, "reference": "irrelevant"}}
    resp = _post(payload)
    assert resp.status_code == 200
    event = WebhookEvent.objects.get(provider="paystack", event_id="555")
    assert event.event_type == "subscription.create"
    assert event.processed_at is not None
