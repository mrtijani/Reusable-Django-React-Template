"""Every notification endpoint is scoped to the caller. There is no org
permission here: a user manages their own inbox and their own preferences."""

from __future__ import annotations

import pytest
from rest_framework.test import APIClient

from domains.accounts.models import User
from domains.notifications import catalogue
from domains.notifications.models import Notification, NotificationPreference

pytestmark = pytest.mark.django_db


@pytest.fixture
def user() -> User:
    return User.objects.create_user(email="reader@example.com", password="pw-12345")


@pytest.fixture
def other() -> User:
    return User.objects.create_user(email="other@example.com", password="pw-12345")


@pytest.fixture
def client(user: User) -> APIClient:
    api = APIClient()
    api.force_authenticate(user=user)
    return api


def make(recipient: User, key: str, *, read: bool = False) -> Notification:
    from django.utils import timezone

    return Notification.objects.create(
        recipient=recipient,
        category=catalogue.SYSTEM,
        event_type=catalogue.SYSTEM_ANNOUNCEMENT,
        title=f"Announcement {key}",
        body="Body text.",
        dedup_key=f"system.announcement:{recipient.pk}:{key}",
        read_at=timezone.now() if read else None,
    )


def test_list_requires_authentication() -> None:
    assert APIClient().get("/api/v1/notifications/").status_code in (401, 403)


def test_list_returns_only_the_callers_notifications(
    client: APIClient, user: User, other: User
) -> None:
    make(user, "mine")
    make(other, "theirs")

    response = client.get("/api/v1/notifications/")

    assert response.status_code == 200
    assert [row["title"] for row in response.data["results"]] == ["Announcement mine"]


def test_list_can_filter_to_unread(client: APIClient, user: User) -> None:
    make(user, "unread")
    make(user, "read", read=True)

    response = client.get("/api/v1/notifications/?unread=true")

    assert [row["title"] for row in response.data["results"]] == ["Announcement unread"]


def test_list_unread_zero_is_not_treated_as_falsy(client: APIClient, user: User) -> None:
    """Only the literal string "true" filters to unread. A future refactor to a
    truthy check would make "0" mean False and silently start hiding read
    notifications — this pins that "0" is not special-cased either way."""
    make(user, "unread")
    make(user, "read", read=True)

    response = client.get("/api/v1/notifications/?unread=0")

    assert {row["title"] for row in response.data["results"]} == {
        "Announcement unread",
        "Announcement read",
    }


def test_unread_count_counts_only_the_caller(client: APIClient, user: User, other: User) -> None:
    make(user, "a")
    make(user, "b")
    make(user, "c", read=True)
    make(other, "d")

    response = client.get("/api/v1/notifications/unread-count/")

    assert response.status_code == 200
    assert response.data == {"unread": 2}


def test_mark_read_marks_the_notification(client: APIClient, user: User) -> None:
    notification = make(user, "a")

    response = client.post(f"/api/v1/notifications/{notification.pk}/read/")

    assert response.status_code == 200
    assert response.data["read_at"] is not None
    notification.refresh_from_db()
    assert notification.read_at is not None


def test_mark_read_on_another_users_notification_is_404_not_403(
    client: APIClient, other: User
) -> None:
    """403 would confirm the id exists. 404 is the no-enumeration answer Phase 2
    established for organizations, applied here for the same reason."""
    theirs = make(other, "a")

    response = client.post(f"/api/v1/notifications/{theirs.pk}/read/")

    assert response.status_code == 404
    theirs.refresh_from_db()
    assert theirs.read_at is None


def test_mark_read_on_a_missing_id_is_404(client: APIClient) -> None:
    assert client.post("/api/v1/notifications/999999/read/").status_code == 404


def test_read_all_marks_every_unread_of_the_caller(
    client: APIClient, user: User, other: User
) -> None:
    make(user, "a")
    make(user, "b")
    theirs = make(other, "c")

    response = client.post("/api/v1/notifications/read-all/")

    assert response.status_code == 200
    assert response.data == {"updated": 2}
    theirs.refresh_from_db()
    assert theirs.read_at is None


def test_preferences_returns_the_full_grid_with_defaults(client: APIClient) -> None:
    response = client.get("/api/v1/notifications/preferences/")

    assert response.status_code == 200
    by_category = {row["category"]: row for row in response.data}
    assert set(by_category) == set(catalogue.CATEGORIES)
    assert by_category[catalogue.BILLING]["channels"]["email"] is True
    assert by_category[catalogue.SYSTEM]["channels"]["email"] is False
    assert by_category[catalogue.BILLING]["label"] == "Billing and subscription"


def test_preferences_put_upserts_overrides(client: APIClient, user: User) -> None:
    response = client.put(
        "/api/v1/notifications/preferences/",
        {
            "preferences": [
                {"category": catalogue.BILLING, "channel": "email", "enabled": False},
            ]
        },
        format="json",
    )

    assert response.status_code == 200
    assert NotificationPreference.objects.filter(
        recipient=user, category=catalogue.BILLING, channel="email", enabled=False
    ).exists()
    by_category = {row["category"]: row for row in response.data}
    assert by_category[catalogue.BILLING]["channels"]["email"] is False


def test_preferences_put_rejects_an_unknown_category(client: APIClient) -> None:
    response = client.put(
        "/api/v1/notifications/preferences/",
        {"preferences": [{"category": "nope", "channel": "email", "enabled": True}]},
        format="json",
    )
    assert response.status_code == 400
