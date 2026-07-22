"""Tenancy workflows.

Business rules live here, not in views or serializers. The last-owner rule in
particular is enforced at this layer so it holds identically for an API call, the
Django admin, a data migration, and a management command — a check in a view
protects exactly one caller.

This module imports domains.access.catalogue, which is a leaf module with no
imports of its own from domains/, so there is no cycle with
domains/access/services.py (which imports this app's models).
"""

from __future__ import annotations

import datetime as dt
from collections.abc import Iterator

from django.db import IntegrityError, transaction
from django.utils.text import slugify

from domains.access import catalogue
from domains.accounts.models import User

from .errors import LastOwnerRemoval, NotAMember
from .models import Membership, Organization, Role, RolePermission

OWNER = "Owner"
ADMIN = "Admin"
MEMBER = "Member"

# The seed. Owner holds everything, because an organization needs one role that
# can always dig itself out. Admin is everything short of destroying the tenant,
# which is the one action that should require the actual owner. Member is the
# derived read-only subset, so a product that adds a `*.view` permission gets it
# here without editing this table.
_SYSTEM_ROLES: tuple[tuple[str, str, frozenset[str]], ...] = (
    (
        OWNER,
        "Full control, including deleting the organization.",
        catalogue.ALL,
    ),
    (
        ADMIN,
        "Manages the organization, its members, and its roles.",
        catalogue.ALL - {catalogue.ORG_DELETE},
    ),
    (
        MEMBER,
        "Read-only access to the organization.",
        catalogue.VIEW_PERMISSIONS,
    ),
)

_SLUG_FALLBACK = "org"


def _slug_candidates(name: str) -> Iterator[str]:
    """Yield the slug to try, then successive `-2`, `-3`, ... fallbacks.

    A generator rather than a pre-computed list because the caller only needs
    the next candidate when the previous one loses a race — see
    `_create_with_unique_slug`.
    """
    base = slugify(name) or _SLUG_FALLBACK
    yield base
    suffix = 2
    while True:
        yield f"{base}-{suffix}"
        suffix += 1


def _create_with_unique_slug(*, name: str, now: dt.datetime) -> Organization:
    """Create the Organization row with a slug that is actually free.

    The slug is the organization's identity in every org-scoped URL, so a
    collision is not a cosmetic problem — it would route one tenant's request at
    another's data. Names that slugify to nothing (non-Latin scripts, punctuation
    only) fall back to a generated slug rather than failing the registration that
    triggered them.

    A pre-check with `.exists()` would leave a gap: two requests creating the
    same name concurrently could both see the slug as free and then both insert,
    with one of them surfacing a raw IntegrityError from the `unique=True`
    constraint instead of a distinct slug. So the database constraint is treated
    as the source of truth: each candidate is attempted inside its own
    savepoint (nested `atomic()`, since this runs inside create_organization's
    outer transaction), and a collision retries with the next candidate rather
    than aborting the whole registration.
    """
    for candidate in _slug_candidates(name):
        try:
            with transaction.atomic():
                return Organization.objects.create(
                    name=name.strip(),
                    slug=candidate,
                    created_at=now,
                )
        except IntegrityError:
            continue
    raise AssertionError("unreachable: _slug_candidates never terminates")


def system_role(*, organization: Organization, name: str) -> Role:
    """Fetch one of the seeded roles by name."""
    return Role.objects.get(organization=organization, name=name, is_system=True)


@transaction.atomic
def create_organization(
    *,
    name: str,
    owner: User,
    now: dt.datetime,
) -> Organization:
    """Create an organization, seed its system roles, and make the creator Owner.

    All of it in one transaction: an organization that exists without roles, or
    with roles but no Owner, is unusable and unrecoverable through the product's
    own surface.
    """
    organization = _create_with_unique_slug(name=name, now=now)

    roles: dict[str, Role] = {}
    for role_name, description, permissions in _SYSTEM_ROLES:
        role = Role.objects.create(
            organization=organization,
            name=role_name,
            is_system=True,
            description=description,
        )
        RolePermission.objects.bulk_create(
            RolePermission(role=role, permission=permission) for permission in sorted(permissions)
        )
        roles[role_name] = role

    Membership.objects.create(
        user=owner,
        organization=organization,
        role=roles[OWNER],
        status=Membership.Status.ACTIVE,
        joined_at=now,
    )
    return organization


def _membership(*, organization: Organization, user: User) -> Membership:
    membership = Membership.objects.filter(organization=organization, user=user).first()
    if membership is None:
        raise NotAMember(f"{user} is not a member of {organization.slug}.")
    return membership


def _locked_active_owners(*, organization: Organization) -> list[Membership]:
    """Lock every ACTIVE Owner membership in this organization and return them.

    This is the row set the last-owner invariant depends on, so it is what gets
    locked — not the Organization row itself. Locking the Organization would
    serialize *every* membership and role write in the tenant behind a single
    row, including ones that have nothing to do with ownership; locking the
    Owner memberships serializes exactly the operations that can race each
    other into zero Owners, and nothing else.

    Without the lock (the bug this fixes): two transactions each removing or
    demoting a DIFFERENT one of the last two Owners could each run
    `.count()` under READ COMMITTED, each see "1 other active Owner", each pass
    the check, and both commit — leaving zero Owners. `select_for_update()`
    makes the second transaction block on the first's locked rows until it
    commits, then re-read and see only one Owner left, exactly like
    `domains.accounts.tokens.consume`'s fix for the same TOCTOU shape.

    Materialized to a list (not left as a lazy queryset later `.count()`'d) so
    the locking SELECT actually executes here, inside the caller's
    `transaction.atomic()` block, rather than being deferred to whatever
    later evaluates it.
    """
    return list(
        Membership.objects.select_for_update().filter(
            organization=organization,
            status=Membership.Status.ACTIVE,
            role__is_system=True,
            role__name=OWNER,
        )
    )


def _other_active_owners(*, organization: Organization, excluding: Membership) -> int:
    """Count active Owners other than this membership, holding a row lock.

    Only ACTIVE memberships count. An invited Owner has accepted nothing and can
    administer nothing, so treating one as cover would let the last real Owner
    leave and strand the organization.
    """
    locked = _locked_active_owners(organization=organization)
    return len([membership for membership in locked if membership.pk != excluding.pk])


def _is_active_owner(membership: Membership) -> bool:
    return (
        membership.status == Membership.Status.ACTIVE
        and membership.role.is_system
        and membership.role.name == OWNER
    )


@transaction.atomic
def remove_member(*, organization: Organization, user: User) -> None:
    """Remove a member, refusing to leave the organization without an Owner."""
    membership = _membership(organization=organization, user=user)

    if _is_active_owner(membership) and not _other_active_owners(
        organization=organization, excluding=membership
    ):
        raise LastOwnerRemoval(f"{organization.slug} would be left with no active Owner.")

    membership.delete()


@transaction.atomic
def assign_role(
    *,
    organization: Organization,
    user: User,
    role: Role,
) -> Membership:
    """Move a member to a different role.

    Demotion is removal by another name as far as the last-owner rule is
    concerned: an organization whose only Owner becomes a Member is just as
    stranded as one whose only Owner was deleted.
    """
    if role.organization_id != organization.pk:
        raise NotAMember(f"Role {role.pk} does not belong to {organization.slug}.")

    membership = _membership(organization=organization, user=user)

    losing_ownership = _is_active_owner(membership) and not (role.is_system and role.name == OWNER)
    if losing_ownership and not _other_active_owners(
        organization=organization, excluding=membership
    ):
        raise LastOwnerRemoval(f"{organization.slug} would be left with no active Owner.")

    membership.role = role
    membership.save(update_fields=["role"])
    return membership
