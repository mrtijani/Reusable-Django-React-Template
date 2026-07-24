"""Notification business rules: who is notified, on which channels, and once only.

This module decides. The delivery layer (tasks/, integrations/) renders and
sends; it makes no decision about whether a message should exist.

It imports django.db and django.utils only — never celery, never django.template,
never integrations. Outbound delivery leaves this module through the DeliveryQueue
port in ports.py, which the delivery layer implements.
"""

from __future__ import annotations

from typing import Any

from domains.accounts.models import User

from . import catalogue
from .models import NotificationPreference


def channel_enabled(*, recipient: User, category: str, channel: str) -> bool:
    """Whether this recipient wants this category on this channel.

    A stored row is an explicit override and wins. Its absence is the normal
    case — rows are written only when a user changes something — so the
    catalogue default is the answer for almost every lookup.
    """
    catalogue.validate_category(category)
    catalogue.validate_channel(channel)

    preference = NotificationPreference.objects.filter(
        recipient=recipient, category=category, channel=channel
    ).first()
    if preference is not None:
        return preference.enabled
    return catalogue.default_enabled(category, channel)


def set_preference(*, recipient: User, category: str, channel: str, enabled: bool) -> None:
    """Upsert one cell of the recipient's category x channel matrix."""
    catalogue.validate_category(category)
    catalogue.validate_channel(channel)

    NotificationPreference.objects.update_or_create(
        recipient=recipient,
        category=category,
        channel=channel,
        defaults={"enabled": enabled},
    )


def preferences_matrix(*, recipient: User) -> list[dict[str, Any]]:
    """The full grid, defaults merged with overrides.

    Returned complete rather than sparse so the UI renders every toggle without
    having to know the catalogue's defaults — the API is the single place the
    default/override merge happens.
    """
    stored = {
        (preference.category, preference.channel): preference.enabled
        for preference in NotificationPreference.objects.filter(recipient=recipient)
    }

    return [
        {
            "category": category,
            "label": spec.label,
            "channels": {
                channel: stored.get((category, channel), spec.defaults[channel])
                for channel in sorted(catalogue.CHANNELS)
            },
        }
        for category, spec in sorted(catalogue.CATEGORIES.items())
    ]
