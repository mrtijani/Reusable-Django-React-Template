"""Password change and reset."""

import datetime as dt

import pytest

from domains.accounts import services
from domains.accounts.errors import InvalidCredentials, InvalidToken
from domains.accounts.models import User

from .conftest import T0, FakeEmailSender

pytestmark = pytest.mark.django_db

RESET_URL = "https://app.example.com/reset"


@pytest.fixture
def user() -> User:
    user = User.objects.create_user(email="a@example.com", password="pw-12345")
    user.is_active = True
    user.email_verified_at = T0
    user.save()
    return user


def test_change_password_requires_the_current_one(user: User) -> None:
    with pytest.raises(InvalidCredentials):
        services.change_password(user=user, current_password="wrong", new_password="pw-67890")


def test_change_password_replaces_the_hash(user: User) -> None:
    services.change_password(user=user, current_password="pw-12345", new_password="pw-67890")
    user.refresh_from_db()
    assert user.check_password("pw-67890") is True


def test_reset_request_emails_a_link(user: User) -> None:
    sender = FakeEmailSender()
    services.request_password_reset(
        email="a@example.com", send_email=sender, now=T0, reset_url=RESET_URL
    )
    assert RESET_URL in sender.last.body


def test_reset_request_for_an_unknown_address_sends_nothing_and_raises_nothing() -> None:
    sender = FakeEmailSender()
    services.request_password_reset(
        email="nobody@example.com", send_email=sender, now=T0, reset_url=RESET_URL
    )
    assert sender.sent == [], "an unknown address must not be told it is unknown"


def test_reset_sets_the_new_password(user: User) -> None:
    sender = FakeEmailSender()
    services.request_password_reset(
        email="a@example.com", send_email=sender, now=T0, reset_url=RESET_URL
    )
    raw = sender.last.body.split(RESET_URL + "?token=")[1].split()[0]

    services.reset_password(raw_token=raw, new_password="pw-67890", now=T0)

    user.refresh_from_db()
    assert user.check_password("pw-67890") is True


def test_reset_token_expires(user: User) -> None:
    sender = FakeEmailSender()
    services.request_password_reset(
        email="a@example.com", send_email=sender, now=T0, reset_url=RESET_URL
    )
    raw = sender.last.body.split(RESET_URL + "?token=")[1].split()[0]
    too_late = T0 + services.RESET_LIFETIME + dt.timedelta(seconds=1)

    with pytest.raises(InvalidToken):
        services.reset_password(raw_token=raw, new_password="pw-67890", now=too_late)
