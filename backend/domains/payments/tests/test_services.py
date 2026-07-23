import dataclasses
import datetime as dt
from unittest import mock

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


def test_record_payment_race_falls_back_to_existing_row(org: Organization) -> None:
    """Two concurrent first-time callers must not raise IntegrityError.

    Forces the pre-check's `.first()` to return None (simulating a caller
    that raced past a genuinely-empty lock, since SELECT ... FOR UPDATE
    locks nothing when zero rows match) while another row with the same
    provider_reference already exists. The create() inside record_payment
    must then hit the unique constraint and the except-branch must re-fetch
    and return the existing row rather than propagating IntegrityError.
    """
    existing = Payment.objects.create(
        organization=org,
        subscription=None,
        amount=500000,
        currency="NGN",
        purpose=Payment.Purpose.INITIAL,
        provider_reference="ref_race",
        status=Payment.Status.SUCCESS,
        created_at=T0,
        paid_at=T0,
    )

    with mock.patch(
        "domains.payments.services.Payment.objects.select_for_update"
    ) as mock_select_for_update:
        mock_select_for_update.return_value.filter.return_value.first.return_value = None
        result = services.record_payment(
            organization=org,
            subscription=None,
            amount=500000,
            currency="NGN",
            purpose=Payment.Purpose.INITIAL,
            provider_reference="ref_race",
            status=Payment.Status.SUCCESS,
            now=T0,
        )

    assert result.pk == existing.pk
    assert Payment.objects.filter(provider_reference="ref_race").count() == 1


def test_save_authorization(org: Organization) -> None:
    gateway = FakePaymentGateway()
    first_result = gateway._result("ref_y", 500000)
    first_method = services.save_authorization(organization=org, result=first_result, now=T0)
    assert first_method.last4 == "4242"

    second_result = gateway._result("ref_z", 750000)
    second_result = dataclasses.replace(second_result, authorization_code="AUTH_second")
    second_method = services.save_authorization(organization=org, result=second_result, now=T0)

    defaults = PaymentMethod.objects.filter(organization=org, is_default=True)
    assert defaults.count() == 1
    assert defaults.get().pk == second_method.pk
    assert defaults.get().pk != first_method.pk


def test_webhook_event_dedup(org: Organization) -> None:
    first, created = services.record_webhook_event(
        provider="paystack", event_id="e1", event_type="charge.success", payload={}, now=T0
    )
    assert created is True
    again, created = services.record_webhook_event(
        provider="paystack", event_id="e1", event_type="charge.success", payload={}, now=T0
    )
    assert created is False
    assert again.pk == first.pk
