"""A deterministic, no-network PaymentGateway for dev and tests.

Every call succeeds and echoes back its inputs, so tests and local
development never depend on Paystack being reachable or configured.
"""

from __future__ import annotations

from domains.payments import ports

from . import signature as signature_module


class StubGateway:
    """Implements domains.payments.ports.PaymentGateway with no network calls."""

    def __init__(self, *, secret: str):
        self._secret = secret

    def initialize_transaction(
        self, *, amount: int, currency: str, email: str, reference: str, metadata: dict
    ) -> ports.InitializedTransaction:
        return ports.InitializedTransaction(
            authorization_url=f"https://pay.test/{reference}",
            reference=reference,
        )

    def verify_transaction(self, *, reference: str) -> ports.ChargeResult:
        return self._success_result(amount=0, reference=reference)

    def charge_authorization(
        self,
        *,
        amount: int,
        currency: str,
        email: str,
        authorization_code: str,
        reference: str,
    ) -> ports.ChargeResult:
        return self._success_result(
            amount=amount, reference=reference, authorization_code=authorization_code
        )

    def verify_webhook_signature(self, *, raw_body: bytes, signature: str) -> bool:
        return signature_module.verify(raw_body=raw_body, signature=signature, secret=self._secret)

    @staticmethod
    def _success_result(
        *, amount: int, reference: str, authorization_code: str = "STUB_AUTH"
    ) -> ports.ChargeResult:
        return ports.ChargeResult(
            success=True,
            reference=reference,
            amount=amount,
            authorization_code=authorization_code,
            customer_code="STUB_CUS",
            last4="4242",
            card_type="visa",
            exp_month="12",
            exp_year="2030",
            failure_reason="",
        )
