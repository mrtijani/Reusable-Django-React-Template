"""Registration and verification as business rules, tested with fakes."""

import datetime as dt

import pytest

from domains.accounts import services
from domains.accounts.errors import EmailAlreadyRegistered, InvalidToken
from domains.accounts.models import User

from .conftest import T0, FakeEmailSender

pytestmark = pytest.mark.django_db

URL = "https://app.example.com/verify"


def register(
    sender: FakeEmailSender, email: str = "new@example.com", now: dt.datetime = T0
) -> User:
    return services.register_user(
        email=email,
        password="pw-12345",
        first_name="Ada",
        last_name="Lovelace",
        send_email=sender,
        now=now,
        verification_url=URL,
    )


def test_registration_creates_an_inactive_unverified_user() -> None:
    user = register(FakeEmailSender())
    assert user.is_active is False
    assert user.email_verified_at is None


def test_registration_stores_the_registrant_s_name() -> None:
    user = register(FakeEmailSender())
    assert user.first_name == "Ada"
    assert user.last_name == "Lovelace"


def test_registration_sends_a_verification_link() -> None:
    sender = FakeEmailSender()
    register(sender)
    assert sender.last.to == "new@example.com"
    assert URL in sender.last.body, "the email must carry the verification link"


def test_the_emailed_token_is_not_the_stored_token() -> None:
    sender = FakeEmailSender()
    user = register(sender)
    stored = user.emailverificationtokens.get()
    assert stored.token_hash not in sender.last.body


def test_duplicate_registration_is_refused() -> None:
    sender = FakeEmailSender()
    register(sender)
    with pytest.raises(EmailAlreadyRegistered):
        register(sender)


def test_duplicate_registration_is_case_insensitive() -> None:
    sender = FakeEmailSender()
    register(sender, email="Person@Example.com")
    with pytest.raises(EmailAlreadyRegistered):
        register(sender, email="person@example.com")


def test_verification_activates_the_account() -> None:
    sender = FakeEmailSender()
    register(sender)
    raw = _token_from(sender.last.body)

    user = services.verify_email(raw_token=raw, now=T0)

    assert user.is_active is True
    assert user.email_verified_at == T0


def test_a_verification_token_cannot_be_reused() -> None:
    sender = FakeEmailSender()
    register(sender)
    raw = _token_from(sender.last.body)
    services.verify_email(raw_token=raw, now=T0)

    with pytest.raises(InvalidToken):
        services.verify_email(raw_token=raw, now=T0)


def test_verification_expires() -> None:
    sender = FakeEmailSender()
    register(sender)
    raw = _token_from(sender.last.body)
    too_late = T0 + services.VERIFICATION_LIFETIME + dt.timedelta(seconds=1)

    with pytest.raises(InvalidToken):
        services.verify_email(raw_token=raw, now=too_late)


def _token_from(body: str) -> str:
    """Pull the raw token off the end of the verification link in the email."""
    return body.split(URL + "?token=")[1].split()[0]
