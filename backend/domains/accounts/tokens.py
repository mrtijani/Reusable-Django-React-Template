"""Issuing and consuming single-use tokens.

Generic over the token model so verification and password reset share one
audited implementation, rather than two near-identical ones that drift apart.
"""

from __future__ import annotations

import datetime as dt
import hashlib
import secrets

from django.db import transaction

from .errors import InvalidToken
from .models import TokenBase, User


def hash_token(raw_token: str) -> str:
    """SHA-256 is correct here, unlike for passwords.

    These tokens are 256 bits of cryptographic randomness, so they are not
    brute-forceable and need no key stretching. Passwords are low-entropy and
    must keep using Django's deliberately slow hashers.

    Public, not private, because domains/organizations reuses it for invitation
    tokens. An Invitation is keyed on an email address that may not yet have a
    user, so it cannot subclass TokenBase — but it must not grow a second,
    unaudited copy of the hashing either.
    """
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def issue[T: TokenBase](
    model: type[T],
    *,
    user: User,
    lifetime: dt.timedelta,
    now: dt.datetime,
) -> tuple[T, str]:
    """Create a token row and return it with the plaintext, which is not stored."""
    raw_token = secrets.token_urlsafe(32)
    row = model._default_manager.create(  # noqa: SLF001
        user=user,
        token_hash=hash_token(raw_token),
        expires_at=now + lifetime,
    )
    return row, raw_token


def consume[T: TokenBase](model: type[T], *, raw_token: str, now: dt.datetime) -> T:
    """Mark a token used and return it, or raise InvalidToken.

    Unknown, expired, and already-used tokens all raise the same error, so
    neither the caller nor an attacker can tell them apart.

    The lookup and the write happen inside one atomic transaction with the
    row locked via SELECT ... FOR UPDATE. Without the lock, two requests that
    present the same raw token concurrently (a doubled password-reset submit,
    a retried email-verification click) could both read used_at as None
    before either writes it, and both would be treated as a valid, single
    use of a token that is supposed to be spent exactly once. The lock makes
    the second caller wait for the first to commit its write, so it then
    observes used_at already set and takes the same InvalidToken path as any
    other already-used token — no new state, no distinguishable behaviour.
    """
    with transaction.atomic():
        try:
            row = model._default_manager.select_for_update().get(  # noqa: SLF001
                token_hash=hash_token(raw_token),
            )
        except model.DoesNotExist as exc:
            raise InvalidToken("Unknown token.") from exc

        if row.used_at is not None:
            raise InvalidToken("Token already used.")
        if row.expires_at <= now:
            raise InvalidToken("Token expired.")

        row.used_at = now
        row.save(update_fields=["used_at"])
        return row
