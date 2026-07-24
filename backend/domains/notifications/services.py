"""Notification business rules: who is notified, on which channels, and once only.

This module decides. The delivery layer (tasks/, integrations/) renders and
sends; it makes no decision about whether a message should exist.

It imports django.db only — never celery, never django.template, never
integrations. Outbound delivery leaves this module through the DeliveryQueue
port in ports.py, which the delivery layer implements.
"""

from __future__ import annotations

import datetime as dt
from collections.abc import Sequence
from functools import partial
from typing import Any

from django.db import transaction
from django.db.models import QuerySet

from domains.accounts.models import User
from domains.organizations.models import Organization

from . import catalogue
from .models import Notification, NotificationDelivery, NotificationPreference
from .ports import DeliveryQueue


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


# The tighter of Notification.title's (200) and NotificationDelivery.subject's
# (255) max_length, since emit() writes the same string to both.
_TITLE_MAX_LENGTH = 200


def _notification_key(*, event_type: str, recipient: User, key: str) -> str:
    return f"{event_type}:{recipient.pk}:{key}"


def _delivery_key(*, event_type: str, recipient: User, channel: str, key: str) -> str:
    return f"{event_type}:{recipient.pk}:{channel}:{key}"


def _enqueue_all(queue: DeliveryQueue, delivery_ids: list[int]) -> None:
    for delivery_id in delivery_ids:
        queue.enqueue(delivery_id=delivery_id)


def emit(
    *,
    event_type: str,
    recipients: Sequence[User],
    title: str,
    key: str,
    queue: DeliveryQueue,
    now: dt.datetime,
    body: str = "",
    data: dict[str, Any] | None = None,
    organization: Organization | None = None,
) -> None:
    """Fan one event out to its recipients across every enabled channel.

    `key` is the caller's stable identifier for THIS occurrence — a subscription
    id plus the period being renewed, a payment reference, an announcement slug.
    It must be the same string on a retry and different for a genuinely new
    occurrence, because it is what makes this call idempotent: re-emitting
    creates no second inbox item and re-enqueues no second email.

    Recipients are passed in, not resolved here: the caller has the org context
    (which member is the owner, who holds billing.manage) and resolving it here
    would couple the notification core to every other domain's models.

    `title` is truncated to fit rather than raising: it lands in two columns
    with different limits — Notification.title (200) and
    NotificationDelivery.subject (255) — and a caller-supplied string
    (interpolating a plan or organization name) overrunning either must not
    blow up the transaction the caller is inside. Truncating to the tighter
    of the two limits keeps the one string identical across both surfaces,
    which is the same "one string, two surfaces" contract the subject/title
    reuse already relies on.
    """
    title = title[:_TITLE_MAX_LENGTH]
    category = catalogue.category_of(event_type)
    payload = dict(data or {})
    context = {
        "title": title,
        "body": body,
        "data": payload,
        "organization_name": organization.name if organization is not None else "",
    }

    queued: list[int] = []

    with transaction.atomic():
        for recipient in recipients:
            for channel in catalogue.CHANNELS:
                if not channel_enabled(recipient=recipient, category=category, channel=channel):
                    continue

                if channel == catalogue.IN_APP:
                    # The in-app channel writes a Notification directly: the row
                    # IS the delivery record, there is nothing to send out.
                    Notification.objects.get_or_create(
                        dedup_key=_notification_key(
                            event_type=event_type, recipient=recipient, key=key
                        ),
                        defaults={
                            "recipient": recipient,
                            "organization": organization,
                            "category": category,
                            "event_type": event_type,
                            "title": title,
                            "body": body,
                            "data": payload,
                            "created_at": now,
                        },
                    )
                    continue

                # Every other enabled channel is outbound: it gets a tracked
                # NotificationDelivery row on that channel. Today that is only
                # EMAIL, but adding a channel to catalogue.CHANNELS is enough
                # for it to be produced here — no second branch to remember.
                delivery, created = NotificationDelivery.objects.get_or_create(
                    dedup_key=_delivery_key(
                        event_type=event_type,
                        recipient=recipient,
                        channel=channel,
                        key=key,
                    ),
                    defaults={
                        "recipient": recipient,
                        "organization": organization,
                        "category": category,
                        "event_type": event_type,
                        "channel": channel,
                        "status": NotificationDelivery.Status.PENDING,
                        "subject": title,
                        "context": context,
                        "created_at": now,
                    },
                )
                # Only a NEWLY created delivery is scheduled. An existing row is
                # either already queued or already sent; re-enqueuing it would
                # be the duplicate this whole key scheme exists to prevent.
                if created:
                    queued.append(delivery.pk)

        # Deferred to commit, NOT called here: a worker that picks the task up
        # while this transaction is still open queries for a row it cannot see
        # yet and reports a delivery that "does not exist". See spec Amendment 2.
        if queued:
            transaction.on_commit(partial(_enqueue_all, queue, queued))


def list_notifications(*, recipient: User, unread_only: bool = False) -> QuerySet[Notification]:
    """This recipient's inbox, newest first (the model's default ordering)."""
    queryset = Notification.objects.filter(recipient=recipient)
    if unread_only:
        queryset = queryset.filter(read_at__isnull=True)
    return queryset


def unread_count(*, recipient: User) -> int:
    return Notification.objects.filter(recipient=recipient, read_at__isnull=True).count()


def mark_read(*, recipient: User, notification_id: int, now: dt.datetime) -> Notification | None:
    """Mark one notification read, or return None if it is not this recipient's.

    Returning None rather than raising is deliberate: the delivery layer turns it
    into a 404, which is the same answer a genuinely missing id gets. A 403 here
    would confirm that someone else's notification id exists — the no-enumeration
    rule Phase 2 established for organizations.

    Re-marking is a no-op rather than an update, so the original read time
    survives a double-click or a retried request.
    """
    notification = Notification.objects.filter(pk=notification_id, recipient=recipient).first()
    if notification is None:
        return None
    if notification.read_at is None:
        notification.read_at = now
        notification.save(update_fields=["read_at"])
    return notification


def mark_all_read(*, recipient: User, now: dt.datetime) -> int:
    """Mark every unread notification of this recipient read. Returns the count."""
    return Notification.objects.filter(recipient=recipient, read_at__isnull=True).update(
        read_at=now
    )
