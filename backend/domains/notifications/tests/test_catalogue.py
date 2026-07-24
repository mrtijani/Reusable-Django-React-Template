"""The catalogue is the vocabulary. A typo here is a notification nobody receives."""

from __future__ import annotations

import pytest

from domains.notifications import catalogue


def test_every_event_maps_to_a_known_category() -> None:
    for event_type, category in catalogue.EVENTS.items():
        assert category in catalogue.CATEGORIES, f"{event_type} names an unknown category"


def test_every_category_declares_a_default_for_every_channel() -> None:
    for category, spec in catalogue.CATEGORIES.items():
        assert set(spec.defaults) == catalogue.CHANNELS, (
            f"{category} must declare a default for exactly the known channels"
        )


def test_category_of_returns_the_events_category() -> None:
    assert catalogue.category_of(catalogue.PAYMENT_FAILED) == catalogue.BILLING


def test_category_of_rejects_an_unknown_event() -> None:
    with pytest.raises(catalogue.UnknownEvent):
        catalogue.category_of("billing.nope")


def test_default_enabled_reads_the_category_spec() -> None:
    assert catalogue.default_enabled(catalogue.BILLING, catalogue.EMAIL) is True
    # System announcements are in-app by default; a user opts INTO emailed ones.
    assert catalogue.default_enabled(catalogue.SYSTEM, catalogue.EMAIL) is False
    assert catalogue.default_enabled(catalogue.SYSTEM, catalogue.IN_APP) is True


def test_default_enabled_rejects_unknown_category_and_channel() -> None:
    with pytest.raises(catalogue.UnknownCategory):
        catalogue.default_enabled("nope", catalogue.EMAIL)
    with pytest.raises(catalogue.UnknownChannel):
        catalogue.default_enabled(catalogue.BILLING, "carrier-pigeon")


def test_validate_channel_accepts_known_and_rejects_unknown() -> None:
    catalogue.validate_channel(catalogue.IN_APP)
    with pytest.raises(catalogue.UnknownChannel):
        catalogue.validate_channel("smoke-signal")


def test_the_catalogue_is_immutable_at_runtime() -> None:
    with pytest.raises(TypeError):
        catalogue.EVENTS["billing.sneaky"] = catalogue.BILLING  # type: ignore[index]
