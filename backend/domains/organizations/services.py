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
import secrets
from collections.abc import Iterable, Iterator

from django.db import IntegrityError, transaction
from django.db.models import QuerySet
from django.utils.text import slugify

from domains.access import catalogue
from domains.accounts.models import User
from domains.accounts.ports import EmailSender
from domains.accounts.tokens import hash_token

from .errors import (
    AlreadyAMember,
    InvalidInvitation,
    LastOwnerRemoval,
    NotAMember,
    RoleInUse,
    SystemRoleImmutable,
)
from .models import Invitation, Membership, Organization, Role, RolePermission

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


def active_memberships(*, user: User) -> QuerySet[Membership]:
    """Every ACTIVE membership a user holds, deterministically ordered.

    This is the canonical "which organizations is this user really in" query —
    the delivery layer (auth's /me/ payload, the organization list endpoint, and
    /me/'s default-organization resolution) all read through this rather than
    each hand-rolling `status=Membership.Status.ACTIVE`, so a future status value
    (e.g. SUSPENDED) only needs to be excluded here.

    Ordered by organization name, then slug. `Organization.name` is a non-unique
    CharField, so ordering by it alone leaves `.first()` — and the order of this
    list itself — non-deterministic whenever a user belongs to two organizations
    that happen to share a name. `slug` is unique, so appending it as a
    tiebreaker fully determines the order.
    """
    return (
        Membership.objects.filter(user=user, status=Membership.Status.ACTIVE)
        .select_related("organization", "role")
        .order_by("organization__name", "organization__slug")
    )


def active_membership(*, user: User, slug: str | None = None) -> Membership | None:
    """The user's ACTIVE membership in the organization identified by `slug`.

    With no slug, this is the first membership in active_memberships' order —
    the session's default organization. With a slug, it is that specific
    membership, or None if the user holds no ACTIVE membership there, which
    covers both "not a member" and "no such organization" identically: the
    delivery layer is the one that decides whether that collapses to a 404,
    never this function.
    """
    memberships = active_memberships(user=user)
    if slug is None:
        return memberships.first()
    return memberships.filter(organization__slug=slug).first()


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


INVITATION_LIFETIME = dt.timedelta(days=14)

_INVITATION_SUBJECT = "You have been invited to join an organization"


def _normalise_email(email: str) -> str:
    return email.strip().lower()


def _require_own_role(*, organization: Organization, role: Role) -> None:
    """Reject a role belonging to another organization.

    Without this check, a caller could hand a foreign role's primary key to an
    invite and grant permissions defined by a tenant they do not control.
    """
    if role.organization_id != organization.pk:
        raise NotAMember(f"Role {role.pk} does not belong to {organization.slug}.")


def _supersede_pending_invitations(*, organization: Organization, email: str) -> list[int]:
    """Lock and delete any prior pending invitation for this (organization, email).

    Locked with `select_for_update()` before deletion, the same pattern as
    `accept_invitation` and the last-owner rule above: without the lock, two
    concurrent callers superseding-and-recreating for the same address could
    each read the same prior row as "still there" before either deletes it.

    Returns the superseded primary keys only so callers/tests can observe that
    something was in fact replaced; the caller does not otherwise need them.
    """
    stale_ids = list(
        Invitation.objects.select_for_update()
        .filter(organization=organization, email=email, accepted_at__isnull=True)
        .values_list("pk", flat=True)
    )
    if stale_ids:
        Invitation.objects.filter(pk__in=stale_ids).delete()
    return stale_ids


def _create_invitation_superseding_pending(
    *,
    organization: Organization,
    email: str,
    role: Role,
    invited_by: User | None,
    now: dt.datetime,
    raw_token: str,
) -> Invitation:
    """Create the new Invitation row, first invalidating any prior pending one.

    Superseding rather than reusing: resending an invitation is a request for a
    fresh, revocable link. Reusing the existing token would mean "resend" does
    nothing observable, and would leave `revoke_invitation` unable to kill an
    old link once a new one has been issued for the same address — exactly the
    gap this fixes. At most one live token may exist per (organization, email)
    at any time.

    A pre-check via `_supersede_pending_invitations` followed by an unguarded
    `create()` would still leave a gap for the case that call cannot cover: two
    concurrent invite_member calls for an address with NO existing pending
    invitation both find nothing to lock, and only the database catches the
    loser. `uniq_pending_invitation_per_org_and_email` (a partial unique
    constraint on rows where `accepted_at IS NULL`) is that backstop, so this
    retries once on IntegrityError exactly like `_create_with_unique_slug`
    above: on retry, `select_for_update()` now finds and supersedes the
    winner's freshly committed row.
    """
    for _ in range(2):
        try:
            with transaction.atomic():
                _supersede_pending_invitations(organization=organization, email=email)
                return Invitation.objects.create(
                    organization=organization,
                    email=email,
                    role=role,
                    token_hash=hash_token(raw_token),
                    expires_at=now + INVITATION_LIFETIME,
                    invited_by=invited_by,
                    created_at=now,
                )
        except IntegrityError:
            continue
    raise AssertionError("unreachable: invite_member retry exhausted")


@transaction.atomic
def invite_member(
    *,
    organization: Organization,
    email: str,
    role: Role,
    invited_by: User | None,
    send_email: EmailSender,
    now: dt.datetime,
    invite_url: str,
) -> Invitation:
    """Invite an address to the organization and email it a single-use link.

    An Invitation row is always written, because it is what carries the token and
    the eventual acceptance. If the address already belongs to a user, a
    Membership is additionally created in `invited` status so the pending invite
    is visible in the member list rather than only in the recipient's inbox. If
    it does not, the Invitation alone stands, and converts when that address
    registers.

    Re-inviting a still-pending address supersedes the earlier invitation: see
    `_create_invitation_superseding_pending`. At most one live token can exist
    per (organization, email) at any time.

    Only the hash is stored; the plaintext exists only in the email.
    """
    _require_own_role(organization=organization, role=role)
    normalised = _normalise_email(email)

    existing = Membership.objects.filter(
        organization=organization,
        user__email=normalised,
        status=Membership.Status.ACTIVE,
    ).exists()
    if existing:
        raise AlreadyAMember(f"{normalised} is already a member of {organization.slug}.")

    raw_token = secrets.token_urlsafe(32)
    invitation = _create_invitation_superseding_pending(
        organization=organization,
        email=normalised,
        role=role,
        invited_by=invited_by,
        now=now,
        raw_token=raw_token,
    )

    user = User.objects.filter(email=normalised).first()
    if user is not None:
        try:
            with transaction.atomic():
                Membership.objects.update_or_create(
                    organization=organization,
                    user=user,
                    defaults={"role": role, "status": Membership.Status.INVITED},
                )
        except IntegrityError:
            # Lost a genuine concurrency race to another writer creating the same
            # (user, organization) membership between our lookup and our insert.
            # The constraint is the source of truth here, same as the slug and
            # invitation races above: the row that won is what should carry this
            # invite's role, so update it in place rather than raising a raw
            # IntegrityError out of the domain.
            Membership.objects.filter(organization=organization, user=user).update(
                role=role, status=Membership.Status.INVITED
            )

    send_email.send(
        to=normalised,
        subject=_INVITATION_SUBJECT,
        body=(
            f"You have been invited to join {organization.name} as {role.name}.\n\n"
            f"{invite_url}?token={raw_token}\n\n"
            "The invitation expires in 14 days."
        ),
    )
    return invitation


@transaction.atomic
def accept_invitation(
    *,
    raw_token: str,
    user: User,
    now: dt.datetime,
) -> Membership:
    """Convert an invitation into an active membership.

    The accepting user's address must match the invited address. Without that
    check a leaked link would become a membership for whoever found it, which is
    the entire threat an invitation token is supposed to contain.

    Unknown, expired, revoked, already-accepted, and mis-addressed invitations
    all raise the same error, so the caller cannot use this to probe which links
    are live.

    The lookup locks the Invitation row with SELECT ... FOR UPDATE, the same
    pattern used by domains.accounts.tokens.consume and the last-owner rule
    above: without it, two concurrent requests presenting the same raw token
    (a doubled submit, a retried click) could both read accepted_at as None
    before either writes it, and both would create a Membership — turning a
    single-use token into a double-accept. The lock makes the second caller
    block until the first commits, then observe accepted_at already set and
    take the same InvalidInvitation path as any other already-accepted token.
    """
    invitation = (
        Invitation.objects.select_for_update().filter(token_hash=hash_token(raw_token)).first()
    )
    if invitation is None:
        raise InvalidInvitation("Unknown invitation.")
    if invitation.accepted_at is not None:
        raise InvalidInvitation("Invitation already accepted.")
    if invitation.expires_at <= now:
        raise InvalidInvitation("Invitation expired.")
    if _normalise_email(user.email) != invitation.email:
        raise InvalidInvitation("Invitation was issued to a different address.")

    membership, _ = Membership.objects.update_or_create(
        organization=invitation.organization,
        user=user,
        defaults={
            "role": invitation.role,
            "status": Membership.Status.ACTIVE,
            "joined_at": now,
        },
    )

    invitation.accepted_at = now
    invitation.save(update_fields=["accepted_at"])
    return membership


@transaction.atomic
def revoke_invitation(*, invitation: Invitation) -> None:
    """Withdraw an invitation and any membership it created in `invited` status.

    The row is deleted rather than flagged: a revoked invitation must not be
    accepted, and the surest way to guarantee that is for its hash to no longer
    exist. An already-accepted invitation is not revocable this way — use
    remove_member, which is where the last-owner rule lives.
    """
    if invitation.accepted_at is not None:
        raise InvalidInvitation("An accepted invitation cannot be revoked.")

    Membership.objects.filter(
        organization=invitation.organization,
        user__email=invitation.email,
        status=Membership.Status.INVITED,
    ).delete()
    invitation.delete()


@transaction.atomic
def create_role(
    *,
    organization: Organization,
    name: str,
    permissions: Iterable[str],
    description: str = "",
) -> Role:
    """Create a custom role holding the given catalogue permissions."""
    validated = catalogue.validate_all(permissions)
    role = Role.objects.create(
        organization=organization,
        name=name.strip(),
        is_system=False,
        description=description,
    )
    RolePermission.objects.bulk_create(
        RolePermission(role=role, permission=permission) for permission in sorted(validated)
    )
    return role


@transaction.atomic
def set_role_permissions(*, role: Role, permissions: Iterable[str]) -> Role:
    """Replace a role's grants wholesale.

    Replace rather than merge, because a role editor that renders checkboxes
    submits the desired end state — merging would make unchecking a box a no-op.

    System roles are refused: an administrator who strips Owner of org.manage
    locks every human out of the organization with no way back through the
    product's own surface.
    """
    if role.is_system:
        raise SystemRoleImmutable(f"{role.name} is a system role and cannot be edited.")

    validated = catalogue.validate_all(permissions)
    RolePermission.objects.filter(role=role).delete()
    RolePermission.objects.bulk_create(
        RolePermission(role=role, permission=permission) for permission in sorted(validated)
    )
    return role


@transaction.atomic
def delete_role(*, role: Role) -> None:
    """Delete a custom role that nobody holds.

    Refusing while it is in use is deliberate: the alternatives are deleting the
    memberships along with it (silent access loss) or silently reassigning those
    people to some other role (silent access change). Both are worse than making
    the caller decide.
    """
    if role.is_system:
        raise SystemRoleImmutable(f"{role.name} is a system role and cannot be deleted.")
    if Membership.objects.filter(role=role).exists():
        raise RoleInUse(f"{role.name} is still assigned to at least one member.")

    RolePermission.objects.filter(role=role).delete()
    role.delete()


def default_organization_name(email: str) -> str:
    """Name a personal organization from an address.

    Nothing better is available at registration — the form asks for an email and
    a password, and asking for an organization name up front is a conversion tax
    on a user who does not yet know what the product is. The name is editable
    afterwards, so the only requirement is that it be recognisable.
    """
    local_part = _normalise_email(email).split("@")[0]
    return f"{local_part}'s organization"


def pending_invitations(*, email: str, now: dt.datetime) -> list[Invitation]:
    """Every live invitation issued to this address.

    Read-only: this does not lock, and must not be used as the basis for a
    mutation. convert_pending_invitations below has its own locked query for
    that reason, rather than calling this one.
    """
    return list(
        Invitation.objects.filter(
            email=_normalise_email(email),
            accepted_at__isnull=True,
            expires_at__gt=now,
        ).select_related("organization", "role")
    )


def _locked_pending_invitations(*, email: str, now: dt.datetime) -> list[Invitation]:
    """Same rows as pending_invitations, locked for the caller that converts them.

    convert_pending_invitations mutates every row this returns (accepted_at,
    plus the Membership it upserts), so it needs the same select_for_update()
    discipline as accept_invitation, _supersede_pending_invitations, and the
    last-owner rule above — this was the one path in the module that had been
    left unlocked. Without it, an invite_member call superseding one of these
    same rows (an admin revoking/reinviting the address mid-registration)
    could delete or replace an invitation between this read and this
    function's write; two concurrent conversions for the same address could
    likewise both read a row as still-pending and both act on it. The lock
    makes the second transaction block until the first commits, then re-read
    accepted_at as already set.
    """
    return list(
        Invitation.objects.select_for_update().filter(
            email=_normalise_email(email),
            accepted_at__isnull=True,
            expires_at__gt=now,
        )
    )


@transaction.atomic
def convert_pending_invitations(
    *,
    user: User,
    now: dt.datetime,
) -> list[Membership]:
    """Turn every live invitation for this user's address into a membership.

    Called when an invited address registers. No token is required here, and that
    is deliberate rather than lax: registering with the invited address is
    already control of that address, and the verification email that follows
    proves it before the account can be used at all. Requiring the emailed token
    as well would strand anyone who clicked "register" instead of the invite
    link.
    """
    memberships: list[Membership] = []
    for invitation in _locked_pending_invitations(email=getattr(user, "email", ""), now=now):
        membership, _ = Membership.objects.update_or_create(
            organization=invitation.organization,
            user=user,
            defaults={
                "role": invitation.role,
                "status": Membership.Status.ACTIVE,
                "joined_at": now,
            },
        )
        invitation.accepted_at = now
        invitation.save(update_fields=["accepted_at"])
        memberships.append(membership)
    return memberships
