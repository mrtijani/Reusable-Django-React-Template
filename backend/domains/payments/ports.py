"""Interfaces the payments domain requires of the outside world.

The domain declares these; integrations/ implements them. That direction is
what lets a second payment provider be added — or Paystack swapped out —
without touching a single line of billing logic. No vendor/SDK types appear
in these signatures; only the domain's own vocabulary.
"""

from __future__ import annotations

import dataclasses
from typing import Protocol


@dataclasses.dataclass(frozen=True)
class InitializedTransaction:
    authorization_url: str
    reference: str


@dataclasses.dataclass(frozen=True)
class ChargeResult:
    success: bool
    reference: str
    amount: int
    authorization_code: str
    customer_code: str
    last4: str
    card_type: str
    exp_month: str
    exp_year: str
    failure_reason: str


class PaymentGateway(Protocol):
    """Delivers charges. Implementations live in integrations/payments/."""

    def initialize_transaction(
        self, *, amount: int, currency: str, email: str, reference: str, metadata: dict
    ) -> InitializedTransaction: ...

    def verify_transaction(self, *, reference: str) -> ChargeResult: ...

    def charge_authorization(
        self,
        *,
        amount: int,
        currency: str,
        email: str,
        authorization_code: str,
        reference: str,
    ) -> ChargeResult: ...

    def verify_webhook_signature(self, *, raw_body: bytes, signature: str) -> bool: ...
