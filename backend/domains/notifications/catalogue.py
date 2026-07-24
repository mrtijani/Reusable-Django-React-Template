"""The notification vocabulary: channels, categories, and events.

Declared in code for the same reason domains/access/catalogue.py is: an event
nothing can deliver is not an event, it is a typo that notifies nobody, forever,
silently. category_of() converts that silent failure into a call-time error.

Per-channel DEFAULTS live on the CATEGORY, not the event, because the preference
matrix a user edits is category x channel. An event-level default would have
nothing to fall back to when channel_enabled() is asked about a category the user
has never touched. See the spec's Amendment 1.

This module imports nothing from domains/ — it is a leaf, so models, services,
and the API layer can all depend on it without a cycle.
"""

from __future__ import annotations

from collections.abc import Mapping
from types import MappingProxyType
from typing import Final, NamedTuple


class UnknownEvent(Exception):
    """An event type that is not in the catalogue."""


class UnknownCategory(Exception):
    """A category that is not in the catalogue."""


class UnknownChannel(Exception):
    """A channel that is not in the catalogue."""


# --- channels ---------------------------------------------------------------
IN_APP: Final = "in_app"
EMAIL: Final = "email"

CHANNELS: Final[frozenset[str]] = frozenset({IN_APP, EMAIL})


# --- categories -------------------------------------------------------------
class CategorySpec(NamedTuple):
    """A preference group: what a user sees one row of toggles for."""

    label: str
    defaults: Mapping[str, bool]


BILLING: Final = "billing"
MEMBERSHIP: Final = "membership"
SYSTEM: Final = "system"

# MappingProxyType, not a plain dict: the catalogue is a compile-time constant,
# and a module-level dict is one stray line away from being mutated at runtime.
CATEGORIES: Final[Mapping[str, CategorySpec]] = MappingProxyType(
    {
        BILLING: CategorySpec(
            label="Billing and subscription",
            defaults=MappingProxyType({IN_APP: True, EMAIL: True}),
        ),
        MEMBERSHIP: CategorySpec(
            label="Organization membership",
            defaults=MappingProxyType({IN_APP: True, EMAIL: True}),
        ),
        SYSTEM: CategorySpec(
            label="System announcements",
            # Deliberately not emailed by default: a product that broadcasts
            # announcements should not mail every user on day one. Opt-in.
            defaults=MappingProxyType({IN_APP: True, EMAIL: False}),
        ),
    }
)


# --- events -----------------------------------------------------------------
PAYMENT_RECEIVED: Final = "billing.payment_received"
PAYMENT_FAILED: Final = "billing.payment_failed"
RENEWAL_UPCOMING: Final = "billing.renewal_upcoming"
SUBSCRIPTION_CANCELED: Final = "billing.subscription_canceled"
SUBSCRIPTION_EXPIRED: Final = "billing.subscription_expired"
SYSTEM_ANNOUNCEMENT: Final = "system.announcement"

# event type -> category. An event attempts EVERY channel; the category's
# preference decides which ones actually fire.
EVENTS: Final[Mapping[str, str]] = MappingProxyType(
    {
        PAYMENT_RECEIVED: BILLING,
        PAYMENT_FAILED: BILLING,
        RENEWAL_UPCOMING: BILLING,
        SUBSCRIPTION_CANCELED: BILLING,
        SUBSCRIPTION_EXPIRED: BILLING,
        SYSTEM_ANNOUNCEMENT: SYSTEM,
    }
)


def category_of(event_type: str) -> str:
    """Return the event's category, raising UnknownEvent if it is not declared."""
    try:
        return EVENTS[event_type]
    except KeyError as exc:
        raise UnknownEvent(event_type) from exc


def validate_channel(channel: str) -> None:
    """Raise UnknownChannel unless the string is a known channel."""
    if channel not in CHANNELS:
        raise UnknownChannel(channel)


def validate_category(category: str) -> None:
    """Raise UnknownCategory unless the string is a known category."""
    if category not in CATEGORIES:
        raise UnknownCategory(category)


def label_of(category: str) -> str:
    """The human label for a category, for the preferences UI."""
    validate_category(category)
    return CATEGORIES[category].label


def default_enabled(category: str, channel: str) -> bool:
    """Whether this channel is on by default for this category.

    This is the fallback channel_enabled() uses when the user has no stored
    preference row — which is the normal case, since rows are written only on
    an explicit override.
    """
    validate_category(category)
    validate_channel(channel)
    return CATEGORIES[category].defaults[channel]
