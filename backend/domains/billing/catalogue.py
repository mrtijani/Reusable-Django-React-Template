"""The entitlement vocabulary: what a plan grants and how product code reads it.

Products replace SEATS / API_ACCESS with their real entitlements. Each entry has a
type and a DEFAULT — the free-tier floor returned when an org has no active
subscription, so resolve_entitlement always yields a definitive answer.

Imports nothing from domains/ — a leaf, like domains/access/catalogue.py.
"""

from __future__ import annotations

import dataclasses
import enum
from collections.abc import Iterable, Mapping
from types import MappingProxyType
from typing import Final


class UnknownEntitlement(Exception):
    """An entitlement key not in the catalogue."""


class EntitlementType(enum.Enum):
    LIMIT = "limit"  # a non-negative integer; UNLIMITED (-1) means no cap
    BOOLEAN = "boolean"  # a feature on/off flag


UNLIMITED: Final[int] = -1


@dataclasses.dataclass(frozen=True)
class Entitlement:
    key: str
    label: str
    type: EntitlementType
    default: int | bool


SEATS: Final = "seats"
API_ACCESS: Final = "api_access"

ENTITLEMENTS: Final[Mapping[str, Entitlement]] = MappingProxyType(
    {
        SEATS: Entitlement(SEATS, "Included member seats", EntitlementType.LIMIT, 1),
        API_ACCESS: Entitlement(
            API_ACCESS, "Programmatic API access", EntitlementType.BOOLEAN, False
        ),
    }
)

ALL: Final[frozenset[str]] = frozenset(ENTITLEMENTS)


def validate(key: str) -> None:
    if key not in ENTITLEMENTS:
        raise UnknownEntitlement(key)


def validate_all(keys: Iterable[str]) -> frozenset[str]:
    validated = frozenset(keys)
    for key in sorted(validated):
        validate(key)
    return validated


def get(key: str) -> Entitlement:
    validate(key)
    return ENTITLEMENTS[key]


def coerce(key: str, raw: str) -> int | bool:
    entry = get(key)
    if entry.type is EntitlementType.BOOLEAN:
        return raw == "true"
    return int(raw)


def serialize(key: str, value: int | bool) -> str:
    entry = get(key)
    if entry.type is EntitlementType.BOOLEAN:
        return "true" if value else "false"
    return str(int(value))
