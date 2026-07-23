"""Billing domain errors.

Re-exports domains.billing.catalogue.UnknownEntitlement so callers of the
billing domain can catch billing errors from one module without reaching
into the catalogue leaf directly.
"""

from __future__ import annotations

from domains.billing.catalogue import UnknownEntitlement

__all__ = ["UnknownEntitlement"]
