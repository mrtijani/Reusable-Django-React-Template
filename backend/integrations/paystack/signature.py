"""Webhook signature verification for Paystack.

Paystack signs each webhook body with HMAC-SHA512 keyed by the account's
secret key. Verifying it is what proves a POST to the webhook endpoint
actually came from Paystack and was not forged or tampered with in transit.
"""

from __future__ import annotations

import hashlib
import hmac


def verify(*, raw_body: bytes, signature: str, secret: str) -> bool:
    expected = hmac.new(secret.encode(), raw_body, hashlib.sha512).hexdigest()
    return hmac.compare_digest(expected, signature)
