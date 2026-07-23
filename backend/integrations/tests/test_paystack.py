"""The Paystack adapter, its stub, signature verification, and the factory
that selects between them.
"""

from __future__ import annotations

import hashlib
import hmac

import httpx
import pytest
from django.core.exceptions import ImproperlyConfigured
from django.test import override_settings

from integrations.paystack import signature
from integrations.paystack.gateway import PaystackGateway
from integrations.paystack.stub import StubGateway


def _sign(body: bytes, secret: str) -> str:
    return hmac.new(secret.encode(), body, hashlib.sha512).hexdigest()


def test_signature_accepts_valid() -> None:
    body = b'{"event":"charge.success"}'
    assert (
        signature.verify(raw_body=body, signature=_sign(body, "sek_test"), secret="sek_test")
        is True
    )


def test_signature_rejects_tampered() -> None:
    body = b'{"event":"charge.success"}'
    assert (
        signature.verify(raw_body=body, signature=_sign(b"other", "sek_test"), secret="sek_test")
        is False
    )


def test_stub_charge_is_deterministic_success() -> None:
    gw = StubGateway(secret="sek_test")
    result = gw.charge_authorization(
        amount=500000,
        currency="NGN",
        email="a@b.co",
        authorization_code="AUTH",
        reference="r1",
    )
    assert result.success is True and result.amount == 500000 and result.reference == "r1"


def test_stub_verify_webhook_signature_delegates_to_signature_module() -> None:
    gw = StubGateway(secret="sek_test")
    body = b'{"event":"charge.success"}'
    assert gw.verify_webhook_signature(raw_body=body, signature=_sign(body, "sek_test")) is True
    assert gw.verify_webhook_signature(raw_body=body, signature="bogus") is False


def test_paystack_gateway_maps_charge() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={
                "data": {
                    "status": "success",
                    "reference": "r1",
                    "amount": 500000,
                    "authorization": {
                        "authorization_code": "AUTH",
                        "last4": "4242",
                        "card_type": "visa",
                        "exp_month": "12",
                        "exp_year": "2030",
                    },
                    "customer": {"customer_code": "CUS"},
                }
            },
        )

    gw = PaystackGateway(secret_key="sek", base_url="https://api.paystack.co")
    gw._client = httpx.Client(
        transport=httpx.MockTransport(handler), base_url="https://api.paystack.co"
    )
    result = gw.charge_authorization(
        amount=500000, currency="NGN", email="a@b.co", authorization_code="AUTH", reference="r1"
    )
    assert result.success and result.last4 == "4242" and result.amount == 500000


@override_settings(PAYMENT_GATEWAY_ADAPTER="stub", PAYSTACK_SECRET_KEY="sek_test")
def test_get_payment_gateway_selects_stub() -> None:
    from integrations.paystack import get_payment_gateway

    assert isinstance(get_payment_gateway(), StubGateway)


@override_settings(
    PAYMENT_GATEWAY_ADAPTER="paystack",
    PAYSTACK_SECRET_KEY="sek_test",
    PAYSTACK_BASE_URL="https://api.paystack.co",
)
def test_get_payment_gateway_selects_paystack() -> None:
    from integrations.paystack import get_payment_gateway

    assert isinstance(get_payment_gateway(), PaystackGateway)


@override_settings(PAYMENT_GATEWAY_ADAPTER="bogus")
def test_get_payment_gateway_unknown_adapter_raises() -> None:
    from integrations.paystack import get_payment_gateway

    with pytest.raises(ImproperlyConfigured):
        get_payment_gateway()
