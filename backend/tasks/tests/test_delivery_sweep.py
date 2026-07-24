"""A delivery that commits but is never enqueued must not be stranded forever.

on_commit guarantees ORDERING (the worker never sees an invisible row), not
DURABILITY (the callback still has to actually run). A process killed between
COMMIT and callback, or a broker outage at callback time, leaves a PENDING row
that no subsequent emit will ever re-enqueue, because get_or_create reports
created=False and emit only enqueues newly created deliveries.
"""

from __future__ import annotations

import datetime as dt
from unittest import mock

import pytest
from django.test import override_settings
from django.utils import timezone

from domains.accounts.models import User
from domains.notifications import catalogue
from domains.notifications.models import NotificationDelivery
from domains.organizations.tests.conftest import org, owner  # noqa: F401  (fixtures)
from tasks.notifications import sweep_stranded_deliveries

pytestmark = pytest.mark.django_db


def make_delivery(
    recipient: User, key: str, *, status: str, age_minutes: int
) -> NotificationDelivery:
    delivery = NotificationDelivery.objects.create(
        recipient=recipient,
        category=catalogue.BILLING,
        event_type=catalogue.PAYMENT_FAILED,
        channel=catalogue.EMAIL,
        status=status,
        subject="Payment failed",
        context={"title": "Payment failed", "body": "b", "data": {}, "organization_name": ""},
        dedup_key=f"billing.payment_failed:{recipient.pk}:email:{key}",
    )
    # created_at has a default, so age it with an explicit UPDATE.
    NotificationDelivery.objects.filter(pk=delivery.pk).update(
        created_at=timezone.now() - dt.timedelta(minutes=age_minutes)
    )
    delivery.refresh_from_db()
    return delivery


@override_settings(NOTIFY_DELIVERY_STALE_AFTER_MINUTES=15)
def test_a_stale_pending_delivery_is_re_enqueued(
    owner: User,  # noqa: F811  (fixture param shadows import)
) -> None:
    stranded = make_delivery(
        owner, "stranded", status=NotificationDelivery.Status.PENDING, age_minutes=60
    )

    with mock.patch("tasks.notifications.CeleryDeliveryQueue") as queue_class:
        sweep_stranded_deliveries()

    queue_class.return_value.enqueue.assert_called_once_with(delivery_id=stranded.pk)


@override_settings(NOTIFY_DELIVERY_STALE_AFTER_MINUTES=15)
def test_a_recent_pending_delivery_is_left_alone(
    owner: User,  # noqa: F811  (fixture param shadows import)
) -> None:
    """It was almost certainly enqueued moments ago and is simply queued.
    Sweeping it would double-send every notification the system emits."""
    make_delivery(owner, "recent", status=NotificationDelivery.Status.PENDING, age_minutes=1)

    with mock.patch("tasks.notifications.CeleryDeliveryQueue") as queue_class:
        sweep_stranded_deliveries()

    queue_class.return_value.enqueue.assert_not_called()


@override_settings(NOTIFY_DELIVERY_STALE_AFTER_MINUTES=15)
@pytest.mark.parametrize(
    "status", [NotificationDelivery.Status.SENT, NotificationDelivery.Status.FAILED]
)
def test_terminal_deliveries_are_never_swept(
    owner: User,  # noqa: F811  (fixture param shadows import)
    status: str,
) -> None:
    make_delivery(owner, f"terminal-{status}", status=status, age_minutes=60)

    with mock.patch("tasks.notifications.CeleryDeliveryQueue") as queue_class:
        sweep_stranded_deliveries()

    queue_class.return_value.enqueue.assert_not_called()


@override_settings(NOTIFY_DELIVERY_STALE_AFTER_MINUTES=15)
def test_one_bad_delivery_does_not_abort_the_batch(
    owner: User,  # noqa: F811  (fixture param shadows import)
) -> None:
    """One organization's bad state must not stop every other delivery in the
    same run — the two-level error handling tasks/billing.py established."""
    first = make_delivery(
        owner, "first", status=NotificationDelivery.Status.PENDING, age_minutes=60
    )
    second = make_delivery(
        owner, "second", status=NotificationDelivery.Status.PENDING, age_minutes=60
    )

    with mock.patch("tasks.notifications.CeleryDeliveryQueue") as queue_class:
        queue_class.return_value.enqueue.side_effect = [RuntimeError("broker down"), None]
        sweep_stranded_deliveries()

    assert queue_class.return_value.enqueue.call_count == 2
    enqueued = {call.kwargs["delivery_id"] for call in queue_class.return_value.enqueue.mock_calls}
    assert enqueued == {first.pk, second.pk}
