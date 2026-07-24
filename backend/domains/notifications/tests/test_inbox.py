from __future__ import annotations

import datetime as dt

import pytest

from domains.accounts.models import User
from domains.notifications import catalogue, services
from domains.notifications.models import Notification

pytestmark = pytest.mark.django_db

NOW = dt.datetime(2026, 1, 1, 12, 0, tzinfo=dt.UTC)


def make(recipient: User, key: str, *, read: bool = False) -> Notification:
    return Notification.objects.create(
        recipient=recipient,
        category=catalogue.SYSTEM,
        event_type=catalogue.SYSTEM_ANNOUNCEMENT,
        title=f"Announcement {key}",
        dedup_key=f"system.announcement:{recipient.pk}:{key}",
        read_at=NOW if read else None,
    )


def test_list_is_scoped_to_the_recipient(owner: User, member: User) -> None:
    make(owner, "a")
    make(member, "b")
    assert [n.recipient for n in services.list_notifications(recipient=owner)] == [owner]


def test_unread_only_filters_out_read_items(owner: User) -> None:
    make(owner, "unread")
    make(owner, "read", read=True)
    unread = services.list_notifications(recipient=owner, unread_only=True)
    assert [n.title for n in unread] == ["Announcement unread"]


def test_unread_count_counts_only_this_recipients_unread(owner: User, member: User) -> None:
    make(owner, "a")
    make(owner, "b")
    make(owner, "c", read=True)
    make(member, "d")
    assert services.unread_count(recipient=owner) == 2


def test_mark_read_sets_the_timestamp_once(owner: User) -> None:
    notification = make(owner, "a")
    marked = services.mark_read(recipient=owner, notification_id=notification.pk, now=NOW)
    assert marked is not None
    assert marked.read_at == NOW

    later = NOW + dt.timedelta(hours=1)
    again = services.mark_read(recipient=owner, notification_id=notification.pk, now=later)
    assert again is not None
    assert again.read_at == NOW, "re-marking must not move the original read time"


def test_mark_read_refuses_another_users_notification(owner: User, member: User) -> None:
    """Returns None rather than raising, so the API can answer 404 and avoid
    confirming that someone else's notification id exists."""
    theirs = make(member, "a")
    assert services.mark_read(recipient=owner, notification_id=theirs.pk, now=NOW) is None
    theirs.refresh_from_db()
    assert theirs.read_at is None


def test_mark_read_returns_none_for_a_missing_id(owner: User) -> None:
    assert services.mark_read(recipient=owner, notification_id=999_999, now=NOW) is None


def test_mark_all_read_marks_only_this_recipients_unread(owner: User, member: User) -> None:
    make(owner, "a")
    make(owner, "b")
    make(owner, "c", read=True)
    theirs = make(member, "d")

    assert services.mark_all_read(recipient=owner, now=NOW) == 2
    assert services.unread_count(recipient=owner) == 0
    theirs.refresh_from_db()
    assert theirs.read_at is None
