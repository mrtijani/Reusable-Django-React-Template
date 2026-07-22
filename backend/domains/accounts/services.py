"""Account workflows.

Every function here receives its infrastructure as an argument — the email
sender and the current time. That is what makes these rules testable with fakes
and independent of how mail is actually delivered. See domains/health/services.py
for the pattern this follows.
"""

from __future__ import annotations

import datetime as dt

from . import tokens
from .errors import EmailAlreadyRegistered
from .models import EmailVerificationToken, User
from .ports import EmailSender

VERIFICATION_LIFETIME = dt.timedelta(hours=24)

_VERIFICATION_SUBJECT = "Confirm your email address"


def register_user(
    *,
    email: str,
    password: str,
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

    user = User.objects.create_user(email=normalised, password=password)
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
