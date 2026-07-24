"""Composing registration's two domain calls.

Registration touches two domains: domains/accounts creates the person, and
domains/organizations gives them somewhere to be. Neither calls the other —
domains/accounts must not import domains/organizations, because "every new user
gets their own organization" is a product policy, not an identity rule, and
because domains/organizations already imports domains/accounts, so the reverse
import would be a genuine cycle between two domains that are meant to be
independently testable.

So the composition lives here, at the delivery layer, where composition belongs.
A generated product that does invite-only onboarding, or that puts everyone in a
single shared tenant, replaces this one small module and leaves both domains
alone.

This module still makes no business decisions. "Convert invitations if there are
any, otherwise create an organization" is a policy statement about which domain
call to make, and every rule inside either call is enforced by the domain.
"""

from __future__ import annotations

import dataclasses
import datetime as dt

from django.db import transaction

from domains.accounts import services as accounts_services
from domains.accounts.models import User
from domains.accounts.ports import EmailSender
from domains.organizations import services as org_services
from domains.organizations.models import Membership


@dataclasses.dataclass(frozen=True)
class RegistrationResult:
    """The new user and the memberships they landed in."""

    # Concrete User, not AbstractBaseUser: accounts_services.register_user
    # already returns the concrete type, and AGENTS.md's "user-model split"
    # note is explicit that service-layer annotations use it — an
    # AbstractBaseUser annotation fails mypy the moment it reaches anything
    # (like user_payload) typed against the concrete model.
    user: User
    memberships: list[Membership]


@dataclasses.dataclass(frozen=True)
class _DeferUntilCommitEmailSender:
    """Wraps an EmailSender so send() fires on transaction.on_commit, not inline.

    accounts_services.register_user calls send_email.send() synchronously,
    while this module's outer transaction.atomic() is still open. With the
    real sender (QueuedEmailSender) that call is `task.delay()` — an immediate
    publish to the Celery broker, not something Django defers on its own. If
    organization creation then fails, the user row rolls back correctly, but
    the "confirm your email" task may already be published — or already run —
    referencing a verification token for a user that no longer exists.

    `transaction.on_commit` is exactly the primitive for this: a callback
    registered inside an atomic block is discarded if that transaction rolls
    back, and runs only once it actually commits. Wrapping happens here, at
    the delivery layer that owns the atomic block, rather than inside
    domains.accounts.services.register_user — the domain has no reason to
    know a transaction surrounds it, or whether the caller composing it needs
    the send deferred at all.
    """

    wrapped: EmailSender

    def send(self, *, to: str, subject: str, body: str, html: str | None = None) -> None:
        transaction.on_commit(
            lambda: self.wrapped.send(to=to, subject=subject, body=body, html=html)
        )


@transaction.atomic
def register_with_organization(
    *,
    email: str,
    password: str,
    first_name: str,
    last_name: str,
    organization_name: str,
    send_email: EmailSender,
    now: dt.datetime,
    verification_url: str,
) -> RegistrationResult:
    """Register a user, then place them in an organization.

    One transaction: a user who exists without any organization cannot see a
    single org-scoped endpoint, so a half-applied registration is worse than a
    failed one.

    A registrant with a live invitation is joining someone else's organization,
    not founding one — creating one anyway would leave every invited user with a
    stray empty tenant on their first login.
    """
    user = accounts_services.register_user(
        email=email,
        password=password,
        first_name=first_name,
        last_name=last_name,
        send_email=_DeferUntilCommitEmailSender(send_email),
        now=now,
        verification_url=verification_url,
    )

    # Invitations convert here, at registration time, per spec §5 — not only on
    # the invited link's own accept flow. This accepts a known, deliberate risk
    # (invitation-squatting before inbox control is proven); see AGENTS.md's
    # Authorization section for the accepted-risk note and the Phase 5
    # security-review item. Do not "fix" this in isolation.
    memberships = org_services.convert_pending_invitations(user=user, now=now)
    if not memberships:
        # The invited path above never reaches here, so organization_name is
        # ignored whenever the registrant is joining someone else's org.
        organization = org_services.create_organization(
            name=organization_name,
            owner=user,
            now=now,
        )
        memberships = list(Membership.objects.filter(organization=organization, user=user))

    return RegistrationResult(user=user, memberships=memberships)
