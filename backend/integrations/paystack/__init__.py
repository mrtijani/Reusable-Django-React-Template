"""Selection of the live payment gateway adapter.

One place decides which implementation is in use, driven by an environment
variable, so swapping providers is a deployment change rather than a code
change. Callers depend on the protocol, never on a concrete class.
"""

from __future__ import annotations

from collections.abc import Callable

from django.conf import settings
from django.core.exceptions import ImproperlyConfigured

from domains.payments.ports import PaymentGateway

from .gateway import PaystackGateway
from .stub import StubGateway

_ADAPTERS: dict[str, Callable[[], PaymentGateway]] = {
    "stub": lambda: StubGateway(secret=settings.PAYSTACK_SECRET_KEY),
    "paystack": lambda: PaystackGateway(
        secret_key=settings.PAYSTACK_SECRET_KEY, base_url=settings.PAYSTACK_BASE_URL
    ),
}


def get_payment_gateway() -> PaymentGateway:
    """Return the adapter named by PAYMENT_GATEWAY_ADAPTER.

    An unknown name raises rather than silently falling back to the stub,
    because a silent fallback in production means real charges stop
    happening with no error anywhere.
    """
    name = str(settings.PAYMENT_GATEWAY_ADAPTER)
    try:
        build = _ADAPTERS[name]
    except KeyError as exc:
        known = ", ".join(sorted(_ADAPTERS))
        raise ImproperlyConfigured(
            f"PAYMENT_GATEWAY_ADAPTER={name!r} is not a known payment gateway adapter. "
            f"Expected one of: {known}."
        ) from exc
    return build()


__all__ = ["PaystackGateway", "StubGateway", "get_payment_gateway"]
