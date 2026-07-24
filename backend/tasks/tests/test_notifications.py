"""The delivery task renders and sends. It decides nothing about who gets mail."""

from __future__ import annotations

from unittest import mock

import pytest

from domains.accounts.models import User
from domains.notifications import catalogue
from domains.notifications.models import NotificationDelivery
from domains.organizations.tests.conftest import org, owner  # noqa: F401  (fixtures)
from tasks.notifications import deliver_notification

pytestmark = pytest.mark.django_db


@pytest.fixture
def delivery(owner: User) -> NotificationDelivery:  # noqa: F811  (fixture param shadows import)
    return NotificationDelivery.objects.create(
        recipient=owner,
        category=catalogue.BILLING,
        event_type=catalogue.PAYMENT_FAILED,
        channel=catalogue.EMAIL,
        subject="Payment failed",
        context={
            "title": "Payment failed",
            "body": "We could not renew Pro.",
            "data": {"plan": "pro"},
            "organization_name": "Acme",
        },
        dedup_key="billing.payment_failed:1:email:sub-1",
    )


def test_delivery_renders_both_parts_and_marks_sent(delivery: NotificationDelivery) -> None:
    with mock.patch("tasks.notifications.get_email_sender") as get_sender:
        sender = get_sender.return_value
        deliver_notification(delivery_id=delivery.pk)

    sender.send.assert_called_once()
    kwargs = sender.send.call_args.kwargs
    assert kwargs["to"] == delivery.recipient.email
    assert kwargs["subject"] == "Payment failed"
    assert "We could not renew Pro." in kwargs["body"], "the text part carries the body"
    assert "<" in kwargs["html"], "the html part must actually be html"
    assert "We could not renew Pro." in kwargs["html"]

    delivery.refresh_from_db()
    assert delivery.status == NotificationDelivery.Status.SENT
    assert delivery.sent_at is not None
    assert delivery.attempts == 1
    assert delivery.error == ""


def test_an_already_sent_delivery_is_not_sent_twice(delivery: NotificationDelivery) -> None:
    """Celery is at-least-once. A redelivered task must not re-mail the user."""
    delivery.status = NotificationDelivery.Status.SENT
    delivery.save(update_fields=["status"])

    with mock.patch("tasks.notifications.get_email_sender") as get_sender:
        deliver_notification(delivery_id=delivery.pk)

    get_sender.return_value.send.assert_not_called()


def test_a_missing_delivery_is_logged_and_does_not_raise() -> None:
    """Nothing to retry: a deleted row will never appear. Raising would retry
    five times over ten minutes for a row that cannot come back."""
    with mock.patch("tasks.notifications.get_email_sender") as get_sender:
        deliver_notification(delivery_id=999_999)
    get_sender.return_value.send.assert_not_called()


def test_a_send_failure_records_the_error_and_re_raises(
    delivery: NotificationDelivery,
) -> None:
    """Re-raising is what marks the task FAILED and lets autoretry fire.
    Swallowing it would make a mail outage invisible — the invariant."""
    with mock.patch("tasks.notifications.get_email_sender") as get_sender:
        get_sender.return_value.send.side_effect = RuntimeError("smtp is down")
        with pytest.raises(RuntimeError):
            deliver_notification(delivery_id=delivery.pk)

    delivery.refresh_from_db()
    assert delivery.attempts == 1
    assert "smtp is down" in delivery.error
    assert delivery.status == NotificationDelivery.Status.PENDING, (
        "still pending: retries remain, so it is not terminally failed yet"
    )


def test_every_catalogue_event_has_both_template_parts() -> None:
    """A missing template must be caught here, not by a user who never got mail."""
    from django.template.loader import get_template

    for event_type in catalogue.EVENTS:
        get_template(f"notifications/email/{event_type}.txt")
        get_template(f"notifications/email/{event_type}.html")
