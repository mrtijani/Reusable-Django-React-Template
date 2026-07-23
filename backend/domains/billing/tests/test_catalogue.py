import pytest

from domains.billing import catalogue


def test_placeholder_entitlements_declared() -> None:
    assert catalogue.SEATS in catalogue.ALL
    assert catalogue.API_ACCESS in catalogue.ALL
    assert catalogue.get(catalogue.SEATS).default == 1
    assert catalogue.get(catalogue.API_ACCESS).default is False


def test_coerce_roundtrips_by_type() -> None:
    assert catalogue.coerce(catalogue.SEATS, "5") == 5
    assert catalogue.coerce(catalogue.SEATS, str(catalogue.UNLIMITED)) == catalogue.UNLIMITED
    assert catalogue.coerce(catalogue.API_ACCESS, "true") is True
    assert catalogue.coerce(catalogue.API_ACCESS, "false") is False
    assert catalogue.serialize(catalogue.API_ACCESS, True) == "true"
    assert catalogue.serialize(catalogue.SEATS, 5) == "5"


def test_unknown_entitlement_rejected() -> None:
    with pytest.raises(catalogue.UnknownEntitlement):
        catalogue.validate("nope")


def test_mapping_is_immutable() -> None:
    with pytest.raises(TypeError):
        catalogue.ENTITLEMENTS["x"] = None  # type: ignore[index]
