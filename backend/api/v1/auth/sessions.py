"""Revoking every outstanding session for a user.

This lives in the delivery layer, not in domains/accounts/services.py, and that
placement is deliberate. "A session is a rotating JWT refresh token recorded in
simplejwt's OutstandingToken table" is a delivery decision. The domain knows
only that a password changed; if it also knew how sessions are represented, a
product could not swap JWTs for opaque server-side sessions without editing
business logic.
"""

from __future__ import annotations

from rest_framework_simplejwt.token_blacklist.models import BlacklistedToken, OutstandingToken

from domains.accounts.models import User


def revoke_all_sessions(user: User) -> None:
    """Blacklist every refresh token this user still holds, on every device.

    Without this, a password reset only ends the session on the device that
    performed it. An attacker holding a stolen refresh token would keep working
    access for the token's full lifetime — which is exactly the situation a
    reset is performed to end.

    Uses bulk_create with ignore_conflicts because a token may already be
    blacklisted by an earlier logout or rotation, and re-revoking must be a
    no-op rather than an IntegrityError.

    This only blacklists refresh tokens. An access token already in a
    device's hands keeps working until it expires on its own, up to
    ACCESS_TOKEN_LIFETIME later — by design, access tokens are never checked
    against a blacklist on every request, since that would mean a database
    hit per authenticated call and defeat the point of using a stateless JWT
    for access. The bounded window this leaves open is the accepted cost of
    that design, not an oversight.
    """
    outstanding = OutstandingToken.objects.filter(user=user)
    BlacklistedToken.objects.bulk_create(
        [BlacklistedToken(token=token) for token in outstanding],
        ignore_conflicts=True,
    )
