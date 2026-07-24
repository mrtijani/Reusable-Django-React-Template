from __future__ import annotations

import pytest

from domains.accounts.models import User
from domains.notifications import catalogue, services
from domains.notifications.models import NotificationPreference

pytestmark = pytest.mark.django_db


def test_absent_row_falls_back_to_the_catalogue_default(owner: User) -> None:
    assert NotificationPreference.objects.count() == 0
    assert (
        services.channel_enabled(
            recipient=owner, category=catalogue.BILLING, channel=catalogue.EMAIL
        )
        is True
    )
    assert (
        services.channel_enabled(
            recipient=owner, category=catalogue.SYSTEM, channel=catalogue.EMAIL
        )
        is False
    )


def test_a_stored_override_beats_the_default(owner: User) -> None:
    services.set_preference(
        recipient=owner, category=catalogue.BILLING, channel=catalogue.EMAIL, enabled=False
    )
    assert (
        services.channel_enabled(
            recipient=owner, category=catalogue.BILLING, channel=catalogue.EMAIL
        )
        is False
    )


def test_a_preference_is_scoped_to_its_recipient(owner: User, member: User) -> None:
    services.set_preference(
        recipient=owner, category=catalogue.BILLING, channel=catalogue.EMAIL, enabled=False
    )
    assert (
        services.channel_enabled(
            recipient=member, category=catalogue.BILLING, channel=catalogue.EMAIL
        )
        is True
    ), "one user's opt-out must not mute another user"


def test_set_preference_is_an_upsert_not_a_duplicate(owner: User) -> None:
    services.set_preference(
        recipient=owner, category=catalogue.BILLING, channel=catalogue.EMAIL, enabled=False
    )
    services.set_preference(
        recipient=owner, category=catalogue.BILLING, channel=catalogue.EMAIL, enabled=True
    )
    assert NotificationPreference.objects.filter(recipient=owner).count() == 1
    assert (
        services.channel_enabled(
            recipient=owner, category=catalogue.BILLING, channel=catalogue.EMAIL
        )
        is True
    )


def test_set_preference_rejects_unknown_category_or_channel(owner: User) -> None:
    with pytest.raises(catalogue.UnknownCategory):
        services.set_preference(
            recipient=owner, category="nope", channel=catalogue.EMAIL, enabled=True
        )
    with pytest.raises(catalogue.UnknownChannel):
        services.set_preference(
            recipient=owner, category=catalogue.BILLING, channel="nope", enabled=True
        )


def test_matrix_returns_every_category_and_channel_with_defaults_merged(owner: User) -> None:
    services.set_preference(
        recipient=owner, category=catalogue.BILLING, channel=catalogue.EMAIL, enabled=False
    )
    matrix = services.preferences_matrix(recipient=owner)

    assert {entry["category"] for entry in matrix} == set(catalogue.CATEGORIES)
    by_category = {entry["category"]: entry for entry in matrix}
    # The override shows through...
    assert by_category[catalogue.BILLING]["channels"][catalogue.EMAIL] is False
    # ...and every untouched cell still carries its default, so the UI always
    # renders a full grid without knowing the defaults itself.
    assert by_category[catalogue.BILLING]["channels"][catalogue.IN_APP] is True
    assert by_category[catalogue.SYSTEM]["channels"][catalogue.EMAIL] is False
    assert by_category[catalogue.BILLING]["label"] == "Billing and subscription"
