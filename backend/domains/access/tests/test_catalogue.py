"""The permission vocabulary.

No database here: the catalogue is code, and asserting it without Django proves
it stays that way.
"""

import pytest

from domains.access import catalogue


def test_the_spec_vocabulary_is_present() -> None:
    assert catalogue.ALL == {
        "org.view",
        "org.manage",
        "org.delete",
        "org.members.view",
        "org.members.invite",
        "org.members.remove",
        "org.roles.view",
        "org.roles.manage",
        "billing.view",
        "billing.manage",
    }


def test_every_permission_has_a_human_label() -> None:
    for permission, label in catalogue.PERMISSIONS.items():
        assert label.strip(), f"{permission} has no label to render in a role editor"


def test_the_catalogue_cannot_be_mutated_at_runtime() -> None:
    with pytest.raises(TypeError):
        catalogue.PERMISSIONS["org.pwn"] = "Owned"  # type: ignore[index]


def test_view_permissions_are_the_read_only_subset() -> None:
    assert catalogue.VIEW_PERMISSIONS == {
        "org.view",
        "org.members.view",
        "org.roles.view",
        "billing.view",
    }


def test_billing_permissions_are_present() -> None:
    assert catalogue.BILLING_VIEW == "billing.view"
    assert catalogue.BILLING_MANAGE == "billing.manage"
    assert {"billing.view", "billing.manage"} <= catalogue.ALL
    assert "billing.view" in catalogue.VIEW_PERMISSIONS
    assert "billing.manage" not in catalogue.VIEW_PERMISSIONS


def test_a_known_permission_validates() -> None:
    catalogue.validate("org.members.invite")  # does not raise


def test_a_typo_is_rejected_at_write_time() -> None:
    with pytest.raises(catalogue.UnknownPermission):
        catalogue.validate("org.member.invite")


def test_validate_all_returns_the_deduplicated_set() -> None:
    assert catalogue.validate_all(["org.view", "org.view", "org.manage"]) == {
        "org.view",
        "org.manage",
    }


def test_validate_all_names_the_offending_permission() -> None:
    with pytest.raises(catalogue.UnknownPermission, match="org.nope"):
        catalogue.validate_all(["org.view", "org.nope"])
