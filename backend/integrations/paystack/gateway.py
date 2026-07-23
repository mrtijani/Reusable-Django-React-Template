"""The real Paystack adapter — the only place httpx and Paystack's JSON shape
may appear. domains/payments/ never imports this module directly; it depends
only on domains.payments.ports.PaymentGateway, and integrations/paystack/__init__.py
is the single place that decides which implementation is wired up.
"""

from __future__ import annotations

import httpx

from domains.payments import ports


class PaystackGateway:
    """Implements domains.payments.ports.PaymentGateway against Paystack's REST API."""

    def __init__(self, *, secret_key: str, base_url: str):
        self._secret = secret_key
        self._client = httpx.Client(
            base_url=base_url,
            headers={"Authorization": f"Bearer {secret_key}"},
            timeout=20.0,
        )

    def initialize_transaction(
        self, *, amount: int, currency: str, email: str, reference: str, metadata: dict
    ) -> ports.InitializedTransaction:
        resp = self._client.post(
            "/transaction/initialize",
            json={
                "amount": amount,
                "currency": currency,
                "email": email,
                "reference": reference,
                "metadata": metadata,
            },
        )
        resp.raise_for_status()
        data = resp.json()["data"]
        return ports.InitializedTransaction(
            authorization_url=data["authorization_url"], reference=data["reference"]
        )

    def verify_transaction(self, *, reference: str) -> ports.ChargeResult:
        resp = self._client.get(f"/transaction/verify/{reference}")
        resp.raise_for_status()
        return self._to_result(resp.json()["data"], reference)

    def charge_authorization(
        self,
        *,
        amount: int,
        currency: str,
        email: str,
        authorization_code: str,
        reference: str,
    ) -> ports.ChargeResult:
        resp = self._client.post(
            "/transaction/charge_authorization",
            json={
                "amount": amount,
                "currency": currency,
                "email": email,
                "authorization_code": authorization_code,
                "reference": reference,
            },
        )
        resp.raise_for_status()
        return self._to_result(resp.json()["data"], reference)

    def verify_webhook_signature(self, *, raw_body: bytes, signature: str) -> bool:
        from integrations.paystack.signature import verify

        return verify(raw_body=raw_body, signature=signature, secret=self._secret)

    @staticmethod
    def _to_result(data: dict, reference: str) -> ports.ChargeResult:
        auth = data.get("authorization", {}) or {}
        success = data.get("status") == "success"
        return ports.ChargeResult(
            success=success,
            reference=data.get("reference", reference),
            amount=data.get("amount", 0),
            authorization_code=auth.get("authorization_code", ""),
            customer_code=(data.get("customer", {}) or {}).get("customer_code", ""),
            last4=auth.get("last4", ""),
            card_type=auth.get("card_type", ""),
            exp_month=auth.get("exp_month", ""),
            exp_year=auth.get("exp_year", ""),
            failure_reason="" if success else (data.get("gateway_response", "") or "failed"),
        )
