import datetime as dt

import pytest

from domains.organizations.models import Organization
from domains.payments import services
from domains.payments.models import Payment, PaymentMethod

from .conftest import FakePaymentGateway

pytestmark = pytest.mark.django_db
T0 = dt.datetime(2026, 1, 1, tzinfo=dt.UTC)


def test_record_payment_is_idempotent(org: Organization) -> None:
    first = services.record_payment(
        organization=org,
        subscription=None,
        amount=500000,
        currency="NGN",
        purpose=Payment.Purpose.INITIAL,
        provider_reference="ref_x",
        status=Payment.Status.SUCCESS,
        now=T0,
    )
    again = services.record_payment(
        organization=org,
        subscription=None,
        amount=500000,
        currency="NGN",
        purpose=Payment.Purpose.INITIAL,
        provider_reference="ref_x",
        status=Payment.Status.SUCCESS,
        now=T0,
    )
    assert first.pk == again.pk
    assert Payment.objects.filter(provider_reference="ref_x").count() == 1


def test_save_authorization(org: Organization) -> None:
    result = FakePaymentGateway()._result("ref_y", 500000)
    method = services.save_authorization(organization=org, result=result, now=T0)
    assert method.last4 == "4242"
    assert PaymentMethod.objects.filter(organization=org, is_default=True).count() == 1


def test_webhook_event_dedup(org: Organization) -> None:
    _, created = services.record_webhook_event(
        provider="paystack", event_id="e1", event_type="charge.success", payload={}, now=T0
    )
    assert created is True
    _, created = services.record_webhook_event(
        provider="paystack", event_id="e1", event_type="charge.success", payload={}, now=T0
    )
    assert created is False
