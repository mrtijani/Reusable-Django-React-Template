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
    # `subject` is deliberately NOT equal to context["title"]: the stored
    # subject field must reach get_email_sender().send() as-is, never the
    # templated title, so a bug that used the wrong string would fail a test
    # pinning this rather than pass by coincidence.
    return NotificationDelivery.objects.create(
        recipient=owner,
        category=catalogue.BILLING,
        event_type=catalogue.PAYMENT_FAILED,
        channel=catalogue.EMAIL,
        subject="Your payment could not be processed",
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
    assert kwargs["subject"] == delivery.subject
    assert kwargs["subject"] != delivery.context["title"], (
        "the subject reuses the stored field, not the templated title"
    )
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


def test_text_part_is_not_html_escaped_but_html_part_is() -> None:
    """A plan or organization name containing &, <, or ' must reach the text
    part unescaped and the html part escaped. Both templates render through
    the same autoescaping Django engine, so the .txt ones need an explicit
    {% autoescape off %} to not corrupt plain-text mail with &amp;/&lt;."""
    from django.template.loader import render_to_string

    context = {
        "title": "Payment failed",
        "body": "Tom & Jerry's <b>Org</b>",
        "data": {},
        "organization_name": "Tom & Jerry's <b>Org</b>",
    }

    text = render_to_string("notifications/email/billing.payment_failed.txt", context)
    html = render_to_string("notifications/email/billing.payment_failed.html", context)

    assert "Tom & Jerry's <b>Org</b>" in text, "the text part must carry the raw value"
    assert "&amp;" not in text
    assert "&lt;" not in text

    assert "Tom & Jerry's <b>Org</b>" not in html, "the html part must escape the same value"
    assert "&amp;" in html
    assert "&lt;" in html


def test_a_concurrent_claim_prevents_a_second_send(delivery: NotificationDelivery) -> None:
    """Reproduces the exact race the stranded-delivery sweep creates: this
    execution's initial read lands (status=PENDING, attempts=0), then —
    before this execution claims the row — a concurrent execution (another
    worker, or the same task redelivered while still sitting in the broker's
    queue) claims it first, bumping `attempts` while leaving `status` PENDING
    (it is still mid-send, not yet SENT). The plain status read at the top of
    deliver_notification cannot see this: PENDING is also true of a delivery
    someone else is actively sending. Only the compare-and-set claim on
    `attempts` catches it: this execution's claim filters on attempts=0,
    which no longer matches, so it must return WITHOUT calling send().
    """
    original_filter = NotificationDelivery.objects.filter

    def racing_filter(*args: object, **kwargs: object):  # type: ignore[no-untyped-def]
        attempts = kwargs.get("attempts")
        if kwargs.get("status") == NotificationDelivery.Status.PENDING and isinstance(
            attempts, int
        ):
            # This is the claim query. Simulate a concurrent winner's claim
            # landing first, under us: it already bumped attempts.
            original_filter(pk=delivery.pk).update(attempts=attempts + 1)
        return original_filter(*args, **kwargs)

    with mock.patch.object(NotificationDelivery.objects, "filter", side_effect=racing_filter):
        with mock.patch("tasks.notifications.get_email_sender") as get_sender:
            deliver_notification(delivery_id=delivery.pk)
            get_sender.return_value.send.assert_not_called()

    delivery.refresh_from_db()
    # Still PENDING: the "concurrent winner" in this test never actually sends
    # (it's a stand-in), only claims — proving THIS execution lost the race
    # and backed off rather than sending a second email.
    assert delivery.status == NotificationDelivery.Status.PENDING
    assert delivery.attempts == 1, "only the concurrent winner's claim bumped attempts"


def test_every_catalogue_event_has_both_template_parts() -> None:
    """A missing template must be caught here, not by a user who never got mail."""
    from django.template.loader import get_template

    for event_type in catalogue.EVENTS:
        get_template(f"notifications/email/{event_type}.txt")
        get_template(f"notifications/email/{event_type}.html")
