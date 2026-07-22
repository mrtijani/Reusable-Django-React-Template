"""Selection of the live email adapter.

One place decides which implementation is in use, driven by an environment
variable, so swapping providers is a deployment change rather than a code
change. Callers depend on the protocol, never on a concrete class.
"""

from __future__ import annotations

from collections.abc import Callable

from django.conf import settings
from django.core.exceptions import ImproperlyConfigured

from domains.accounts.ports import EmailSender

from .console import ConsoleEmailSender
from .smtp import SmtpEmailSender

_ADAPTERS: dict[str, Callable[[], EmailSender]] = {
    "console": ConsoleEmailSender,
    "smtp": SmtpEmailSender,
}


def get_email_sender() -> EmailSender:
    """Return the adapter named by EMAIL_BACKEND_ADAPTER.

    An unknown name raises rather than falling back to the console, because a
    silent fallback in production means mail stops arriving with no error
    anywhere.
    """
    name = str(settings.EMAIL_BACKEND_ADAPTER)
    try:
        build = _ADAPTERS[name]
    except KeyError as exc:
        known = ", ".join(sorted(_ADAPTERS))
        raise ImproperlyConfigured(
            f"EMAIL_BACKEND_ADAPTER={name!r} is not a known email adapter. "
            f"Expected one of: {known}."
        ) from exc
    return build()


__all__ = ["ConsoleEmailSender", "SmtpEmailSender", "get_email_sender"]
