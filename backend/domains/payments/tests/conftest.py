"""Fixtures shared by the payments domain tests.

Reuses the org/owner fixtures from the organizations tests rather than
redefining organization-creation logic here: one owner, one org fixture,
no drift.
"""

from __future__ import annotations

import dataclasses
from typing import Any

from domains.organizations.tests.conftest import org, owner
from domains.payments import ports

__all__ = ["org", "owner", "FakePaymentGateway"]


@dataclasses.dataclass
class _Call:
    name: str
    kwargs: dict[str, Any]


class FakePaymentGateway:
    """Records calls and returns canned results. Satisfies ports.PaymentGateway."""

    def __init__(self, *, succeed: bool = True, valid_signature: bool = True) -> None:
        self.calls: list[_Call] = []
        self.succeed = succeed
        self.valid_signature = valid_signature

    def initialize_transaction(
        self,
        *,
        amount: int,
        currency: str,
        email: str,
        reference: str,
        metadata: dict[str, Any],
    ) -> ports.InitializedTransaction:
        self.calls.append(
            _Call(
                "initialize",
                {
                    "amount": amount,
                    "currency": currency,
                    "email": email,
                    "reference": reference,
                    "metadata": metadata,
                },
            )
        )
        return ports.InitializedTransaction(
            authorization_url=f"https://pay.test/{reference}", reference=reference
        )

    def _result(self, reference: str, amount: int) -> ports.ChargeResult:
        return ports.ChargeResult(
            success=self.succeed,
            reference=reference,
            amount=amount,
            authorization_code="AUTH_test",
            customer_code="CUS_test",
            last4="4242",
            card_type="visa",
            exp_month="12",
            exp_year="2030",
            failure_reason="" if self.succeed else "declined",
        )

    def verify_transaction(self, *, reference: str) -> ports.ChargeResult:
        self.calls.append(_Call("verify", {"reference": reference}))
        return self._result(reference, 0)

    def charge_authorization(
        self,
        *,
        amount: int,
        currency: str,
        email: str,
        authorization_code: str,
        reference: str,
    ) -> ports.ChargeResult:
        self.calls.append(
            _Call(
                "charge",
                {
                    "amount": amount,
                    "currency": currency,
                    "email": email,
                    "authorization_code": authorization_code,
                    "reference": reference,
                },
            )
        )
        return self._result(reference, amount)

    def verify_webhook_signature(self, *, raw_body: bytes, signature: str) -> bool:
        return self.valid_signature
