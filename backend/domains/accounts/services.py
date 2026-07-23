"""Account workflows.

Every function here receives its infrastructure as an argument — the email
sender and the current time. That is what makes these rules testable with fakes
and independent of how mail is actually delivered. See domains/health/services.py
for the pattern this follows.
"""

from __future__ import annotations

import datetime as dt

from . import tokens
from .errors import EmailAlreadyRegistered, EmailNotVerified, InvalidCredentials
from .models import EmailVerificationToken, PasswordResetToken, User
from .ports import EmailSender

VERIFICATION_LIFETIME = dt.timedelta(hours=24)

_VERIFICATION_SUBJECT = "Confirm your email address"


def register_user(
    *,
    email: str,
    password: str,
    first_name: str,
    last_name: str,
    send_email: EmailSender,
    now: dt.datetime,
    verification_url: str,
) -> User:
    """Create an unverified account and email a verification link.

    The account is inactive until the address is verified, so registering with
    someone else's email cannot produce a usable account.
    """
    normalised = email.strip().lower()
    if User.objects.filter(email=normalised).exists():
        raise EmailAlreadyRegistered(normalised)

    user = User.objects.create_user(
        email=normalised, password=password, first_name=first_name, last_name=last_name
    )
    _, raw_token = tokens.issue(
        EmailVerificationToken,
        user=user,
        lifetime=VERIFICATION_LIFETIME,
        now=now,
    )
    send_email.send(
        to=user.email,
        subject=_VERIFICATION_SUBJECT,
        body=(
            "Confirm your email address by opening this link:\n\n"
            f"{verification_url}?token={raw_token}\n\n"
            "The link expires in 24 hours."
        ),
    )
    return user


def verify_email(*, raw_token: str, now: dt.datetime) -> User:
    """Consume a verification token and activate the account."""
    row = tokens.consume(EmailVerificationToken, raw_token=raw_token, now=now)
    user = row.user
    user.email_verified_at = now
    user.is_active = True
    user.save(update_fields=["email_verified_at", "is_active"])
    return user


def resend_verification(
    *,
    email: str,
    send_email: EmailSender,
    now: dt.datetime,
    verification_url: str,
) -> None:
    """Re-issue a verification link, saying nothing about whether the account exists.

    Returning silently for unknown or already-verified addresses is deliberate:
    a caller-visible difference would turn this into an account-enumeration
    oracle.
    """
    user = User.objects.filter(email=email.strip().lower(), email_verified_at=None).first()
    if user is None:
        return

    _, raw_token = tokens.issue(
        EmailVerificationToken,
        user=user,
        lifetime=VERIFICATION_LIFETIME,
        now=now,
    )
    send_email.send(
        to=user.email,
        subject=_VERIFICATION_SUBJECT,
        body=(
            "Confirm your email address by opening this link:\n\n"
            f"{verification_url}?token={raw_token}\n\n"
            "The link expires in 24 hours."
        ),
    )


RESET_LIFETIME = dt.timedelta(hours=1)

_RESET_SUBJECT = "Reset your password"


def authenticate(*, email: str, password: str) -> User:
    """Return the user for these credentials, or raise.

    An unknown email and a wrong password raise the same error, so the caller
    cannot use this to discover which addresses are registered. An unverified
    address raises a distinct error because the user needs actionable guidance
    and has already proven they know the password.
    """
    user = User.objects.filter(email=email.strip().lower()).first()
    if user is None or not user.check_password(password):
        raise InvalidCredentials("Invalid email or password.")
    if not user.is_verified:
        raise EmailNotVerified(user.email)
    if not user.is_active:
        raise InvalidCredentials("Invalid email or password.")
    return user


def change_password(*, user: User, current_password: str, new_password: str) -> None:
    """Replace a password, proving ownership with the current one."""
    if not user.check_password(current_password):
        raise InvalidCredentials("Current password is incorrect.")
    user.set_password(new_password)
    user.save(update_fields=["password"])


def request_password_reset(
    *,
    email: str,
    send_email: EmailSender,
    now: dt.datetime,
    reset_url: str,
) -> None:
    """Email a reset link if the address is registered; say nothing either way.

    This returns None for both known and unknown addresses. The delivery layer
    responds 204 regardless, so the endpoint cannot be used to enumerate
    accounts.
    """
    user = User.objects.filter(email=email.strip().lower(), is_active=True).first()
    if user is None:
        return

    _, raw_token = tokens.issue(PasswordResetToken, user=user, lifetime=RESET_LIFETIME, now=now)
    send_email.send(
        to=user.email,
        subject=_RESET_SUBJECT,
        body=(
            "Reset your password by opening this link:\n\n"
            f"{reset_url}?token={raw_token}\n\n"
            "The link expires in one hour. If you did not request this, ignore it."
        ),
    )


def reset_password(*, raw_token: str, new_password: str, now: dt.datetime) -> User:
    """Consume a reset token and set a new password."""
    row = tokens.consume(PasswordResetToken, raw_token=raw_token, now=now)
    user = row.user
    user.set_password(new_password)
    user.save(update_fields=["password"])
    return user


def deactivate_user(*, user: User) -> None:
    """Suspend an account without deleting it."""
    user.is_active = False
    user.save(update_fields=["is_active"])


def reactivate_user(*, user: User) -> None:
    """Restore a suspended account. Verification status is unaffected."""
    user.is_active = True
    user.save(update_fields=["is_active"])
