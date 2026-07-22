"""Credential checking. Knows nothing about tokens, cookies, or HTTP."""

import pytest

from domains.accounts import services
from domains.accounts.errors import EmailNotVerified, InvalidCredentials
from domains.accounts.models import User

from .conftest import T0

pytestmark = pytest.mark.django_db


@pytest.fixture
def verified_user() -> User:
    user = User.objects.create_user(email="a@example.com", password="pw-12345")
    user.is_active = True
    user.email_verified_at = T0
    user.save()
    return user


def test_correct_credentials_return_the_user(verified_user: User) -> None:
    assert services.authenticate(email="a@example.com", password="pw-12345") == verified_user


def test_email_match_is_case_insensitive(verified_user: User) -> None:
    assert services.authenticate(email="A@Example.com", password="pw-12345") == verified_user


def test_wrong_password_is_refused(verified_user: User) -> None:
    with pytest.raises(InvalidCredentials):
        services.authenticate(email="a@example.com", password="wrong")


def test_unknown_email_is_refused_the_same_way() -> None:
    with pytest.raises(InvalidCredentials):
        services.authenticate(email="nobody@example.com", password="pw-12345")


def test_unverified_account_is_refused_distinctly() -> None:
    User.objects.create_user(email="new@example.com", password="pw-12345")
    with pytest.raises(EmailNotVerified):
        services.authenticate(email="new@example.com", password="pw-12345")


def test_deactivated_account_cannot_authenticate(verified_user: User) -> None:
    services.deactivate_user(user=verified_user)
    with pytest.raises(InvalidCredentials):
        services.authenticate(email="a@example.com", password="pw-12345")
