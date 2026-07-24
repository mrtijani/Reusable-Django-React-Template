"""emit() is the fan-out. Its two hard requirements are idempotency and
not enqueuing work before the rows it refers to are visible."""

from __future__ import annotations

import datetime as dt

import pytest
from pytest_django.fixtures import DjangoCaptureOnCommitCallbacks

from domains.accounts.models import User
from domains.notifications import catalogue, services
from domains.notifications.models import Notification, NotificationDelivery
from domains.organizations.models import Organization

pytestmark = pytest.mark.django_db

NOW = dt.datetime(2026, 1, 1, 12, 0, tzinfo=dt.UTC)


class FakeQueue:
    """Records what would have been enqueued. No Celery in domain tests."""

    def __init__(self) -> None:
        self.enqueued: list[int] = []

    def enqueue(self, *, delivery_id: int) -> None:
        self.enqueued.append(delivery_id)


def emit_payment_failed(recipient: User, org: Organization, queue: FakeQueue, key: str) -> None:
    services.emit(
        event_type=catalogue.PAYMENT_FAILED,
        recipients=[recipient],
        title="Payment failed",
        body="We could not renew Pro.",
        data={"plan": "pro"},
        organization=org,
        key=key,
        queue=queue,
        now=NOW,
    )


def test_emit_creates_an_inbox_item_and_a_pending_email_delivery(
    django_capture_on_commit_callbacks: DjangoCaptureOnCommitCallbacks,
    owner: User,
    org: Organization,
) -> None:
    queue = FakeQueue()
    with django_capture_on_commit_callbacks(execute=True):
        emit_payment_failed(owner, org, queue, key="sub-1")

    notification = Notification.objects.get(recipient=owner)
    assert notification.title == "Payment failed"
    assert notification.category == catalogue.BILLING
    assert notification.organization == org
    assert notification.data == {"plan": "pro"}
    assert notification.read_at is None

    delivery = NotificationDelivery.objects.get(recipient=owner)
    assert delivery.channel == catalogue.EMAIL
    assert delivery.status == NotificationDelivery.Status.PENDING
    assert delivery.subject == "Payment failed", "the in-app title doubles as the subject"
    assert queue.enqueued == [delivery.pk]


def test_emit_is_idempotent_on_the_same_key(
    django_capture_on_commit_callbacks: DjangoCaptureOnCommitCallbacks,
    owner: User,
    org: Organization,
) -> None:
    """A retried task, a redelivered webhook, an overlapping beat run — all of
    these re-emit the same event, and none may duplicate it."""
    queue = FakeQueue()
    with django_capture_on_commit_callbacks(execute=True):
        emit_payment_failed(owner, org, queue, key="sub-1")
    first_enqueued = list(queue.enqueued)

    with django_capture_on_commit_callbacks(execute=True):
        emit_payment_failed(owner, org, queue, key="sub-1")

    assert Notification.objects.count() == 1
    assert NotificationDelivery.objects.count() == 1
    assert queue.enqueued == first_enqueued, "a duplicate emit must not re-enqueue delivery"


def test_a_different_key_is_a_different_notification(
    django_capture_on_commit_callbacks: DjangoCaptureOnCommitCallbacks,
    owner: User,
    org: Organization,
) -> None:
    queue = FakeQueue()
    with django_capture_on_commit_callbacks(execute=True):
        emit_payment_failed(owner, org, queue, key="sub-1")
        emit_payment_failed(owner, org, queue, key="sub-2")

    assert Notification.objects.count() == 2
    assert NotificationDelivery.objects.count() == 2


def test_the_in_app_channel_can_be_muted_without_muting_email(
    django_capture_on_commit_callbacks: DjangoCaptureOnCommitCallbacks,
    owner: User,
    org: Organization,
) -> None:
    services.set_preference(
        recipient=owner, category=catalogue.BILLING, channel=catalogue.IN_APP, enabled=False
    )
    queue = FakeQueue()
    with django_capture_on_commit_callbacks(execute=True):
        emit_payment_failed(owner, org, queue, key="sub-1")

    assert Notification.objects.count() == 0
    assert NotificationDelivery.objects.count() == 1


def test_the_email_channel_can_be_muted_without_muting_in_app(
    django_capture_on_commit_callbacks: DjangoCaptureOnCommitCallbacks,
    owner: User,
    org: Organization,
) -> None:
    services.set_preference(
        recipient=owner, category=catalogue.BILLING, channel=catalogue.EMAIL, enabled=False
    )
    queue = FakeQueue()
    with django_capture_on_commit_callbacks(execute=True):
        emit_payment_failed(owner, org, queue, key="sub-1")

    assert Notification.objects.count() == 1
    assert NotificationDelivery.objects.count() == 0
    assert queue.enqueued == [], "nothing to deliver means nothing to enqueue"


def test_fan_out_reaches_every_recipient_independently(
    django_capture_on_commit_callbacks: DjangoCaptureOnCommitCallbacks,
    owner: User,
    member: User,
    org: Organization,
) -> None:
    queue = FakeQueue()
    with django_capture_on_commit_callbacks(execute=True):
        services.emit(
            event_type=catalogue.PAYMENT_FAILED,
            recipients=[owner, member],
            title="Payment failed",
            organization=org,
            key="sub-1",
            queue=queue,
            now=NOW,
        )

    assert Notification.objects.count() == 2, "both get the in-app item"
    assert NotificationDelivery.objects.count() == 2, "both get the email too"
    assert len(queue.enqueued) == 2, "each recipient's delivery is enqueued independently"


def test_an_overlong_title_is_truncated_not_raised(
    django_capture_on_commit_callbacks: DjangoCaptureOnCommitCallbacks,
    owner: User,
    org: Organization,
) -> None:
    """Notification.title (200) and NotificationDelivery.subject (255) both
    cap the same caller-supplied title. A plan or organization name pushing it
    past 200 chars must be truncated, not raise a DataError inside the
    caller's transaction."""
    queue = FakeQueue()
    long_title = "x" * 500

    with django_capture_on_commit_callbacks(execute=True):
        services.emit(
            event_type=catalogue.PAYMENT_FAILED,
            recipients=[owner],
            title=long_title,
            organization=org,
            key="sub-1",
            queue=queue,
            now=NOW,
        )

    notification = Notification.objects.get(recipient=owner)
    delivery = NotificationDelivery.objects.get(recipient=owner)
    assert len(notification.title) == 200
    assert delivery.subject == notification.title


def test_emit_rejects_an_event_that_is_not_in_the_catalogue(owner: User) -> None:
    with pytest.raises(catalogue.UnknownEvent):
        services.emit(
            event_type="billing.not_declared",
            recipients=[owner],
            title="Nope",
            key="k",
            queue=FakeQueue(),
            now=NOW,
        )


def test_delivery_carries_the_render_context(
    django_capture_on_commit_callbacks: DjangoCaptureOnCommitCallbacks,
    owner: User,
    org: Organization,
) -> None:
    """The template renders from this days later on a retry, so everything it
    needs must be captured at emit time, not looked up at send time."""
    queue = FakeQueue()
    with django_capture_on_commit_callbacks(execute=True):
        emit_payment_failed(owner, org, queue, key="sub-1")

    context = NotificationDelivery.objects.get().context
    assert context["title"] == "Payment failed"
    assert context["body"] == "We could not renew Pro."
    assert context["data"] == {"plan": "pro"}
    assert context["organization_name"] == org.name


def test_a_new_catalogue_channel_produces_a_delivery_row(
    django_capture_on_commit_callbacks: DjangoCaptureOnCommitCallbacks,
    owner: User,
    org: Organization,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A channel added to catalogue.CHANNELS must be treated as outbound by
    emit() without a matching new `if` branch — otherwise it silently does
    nothing at emit time despite passing test_catalogue.py."""
    from types import MappingProxyType

    monkeypatch.setattr(catalogue, "CHANNELS", frozenset(catalogue.CHANNELS | {"sms"}))
    monkeypatch.setattr(
        catalogue,
        "CATEGORIES",
        MappingProxyType(
            {
                category: catalogue.CategorySpec(
                    label=spec.label,
                    defaults=MappingProxyType({**spec.defaults, "sms": True}),
                )
                for category, spec in catalogue.CATEGORIES.items()
            }
        ),
    )

    queue = FakeQueue()
    with django_capture_on_commit_callbacks(execute=True):
        emit_payment_failed(owner, org, queue, key="sub-1")

    sms_delivery = NotificationDelivery.objects.get(recipient=owner, channel="sms")
    assert sms_delivery.status == NotificationDelivery.Status.PENDING
    assert sms_delivery.pk in queue.enqueued


def test_nothing_is_enqueued_before_the_transaction_commits(
    django_capture_on_commit_callbacks: DjangoCaptureOnCommitCallbacks,
    owner: User,
    org: Organization,
) -> None:
    """Enqueuing inside the transaction races the worker: it can look up a row
    the committing transaction has not made visible yet. on_commit is the fix."""
    queue = FakeQueue()
    with django_capture_on_commit_callbacks(execute=True) as callbacks:
        emit_payment_failed(owner, org, queue, key="sub-1")
        assert queue.enqueued == [], "enqueue must be deferred to on_commit"

    assert len(callbacks) == 1
    assert len(queue.enqueued) == 1
