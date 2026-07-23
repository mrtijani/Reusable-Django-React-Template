"""The test-only verification-token command.

It exists so the Playwright flow can verify an account without scraping logs.
Its refusal to run outside DEBUG is the part that matters — that is what keeps a
convenience for tests from becoming an account-takeover primitive in production.
"""

import io

import pytest
from django.core.management import call_command
from django.core.management.base import CommandError
from pytest_django.fixtures import SettingsWrapper

from domains.accounts import services, tokens
from domains.accounts.models import EmailVerificationToken, User

from .conftest import T0

pytestmark = pytest.mark.django_db


@pytest.fixture
def user() -> User:
    return User.objects.create_user(email="a@example.com", password="pw-12345")


def test_it_prints_a_usable_token(user: User, settings: SettingsWrapper) -> None:
    settings.DEBUG = True
    out = io.StringIO()

    call_command("issue_verification_token", "a@example.com", stdout=out)
    raw = out.getvalue().strip()

    verified = services.verify_email(raw_token=raw, now=T0)
    assert verified == user


def test_the_printed_token_is_not_what_is_stored(user: User, settings: SettingsWrapper) -> None:
    settings.DEBUG = True
    out = io.StringIO()

    call_command("issue_verification_token", "a@example.com", stdout=out)
    raw = out.getvalue().strip()

    assert EmailVerificationToken.objects.get().token_hash != raw
    assert tokens.hash_token(raw) == EmailVerificationToken.objects.get().token_hash


def test_it_refuses_to_run_outside_debug(user: User, settings: SettingsWrapper) -> None:
    settings.DEBUG = False
    with pytest.raises(CommandError):
        call_command("issue_verification_token", "a@example.com", stdout=io.StringIO())


def test_it_reports_an_unknown_address(settings: SettingsWrapper) -> None:
    settings.DEBUG = True
    with pytest.raises(CommandError):
        call_command("issue_verification_token", "nobody@example.com", stdout=io.StringIO())
