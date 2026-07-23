import pytest
from django.db import IntegrityError

from domains.organizations.models import Organization
from domains.payments.models import Payment, WebhookEvent

pytestmark = pytest.mark.django_db


def test_provider_reference_is_unique(org: Organization) -> None:
    Payment.objects.create(
        organization=org,
        amount=500000,
        currency="NGN",
        status=Payment.Status.SUCCESS,
        purpose=Payment.Purpose.INITIAL,
        provider_reference="ref_1",
    )
    with pytest.raises(IntegrityError):
        Payment.objects.create(
            organization=org,
            amount=500000,
            currency="NGN",
            status=Payment.Status.SUCCESS,
            purpose=Payment.Purpose.RENEWAL,
            provider_reference="ref_1",
        )


def test_webhook_event_dedup_key(org: Organization) -> None:
    WebhookEvent.objects.create(
        provider="paystack", event_id="evt_1", event_type="charge.success", payload={}
    )
    with pytest.raises(IntegrityError):
        WebhookEvent.objects.create(
            provider="paystack", event_id="evt_1", event_type="charge.success", payload={}
        )
