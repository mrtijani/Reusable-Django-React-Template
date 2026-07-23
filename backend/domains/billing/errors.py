"""Billing domain errors.

Re-exports domains.billing.catalogue.UnknownEntitlement so callers of the
billing domain can catch billing errors from one module without reaching
into the catalogue leaf directly.
"""

from __future__ import annotations

from domains.billing.catalogue import UnknownEntitlement

__all__ = [
    "AlreadySubscribed",
    "BillingError",
    "NoActiveSubscription",
    "NoPaymentMethod",
    "SamePlan",
    "UnknownEntitlement",
]


class BillingError(Exception):
    """Base for billing domain errors."""


class AlreadySubscribed(BillingError):
    """The organization already has a non-terminal subscription."""


class NoActiveSubscription(BillingError):
    """The organization has no non-terminal subscription."""


class NoPaymentMethod(BillingError):
    """No saved authorization to charge."""


class SamePlan(BillingError):
    """A plan change targeting the current plan."""
