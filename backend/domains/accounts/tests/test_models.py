"""The user model's own invariants, independent of any workflow."""

import pytest
from django.contrib.auth import get_user_model
from django.db import IntegrityError, transaction

pytestmark = pytest.mark.django_db

User = get_user_model()


def test_user_is_identified_by_email() -> None:
    user = User.objects.create_user(email="Person@Example.com", password="pw-12345")
    assert user.email == "person@example.com", "email must be normalised to lowercase"
    assert user.get_username() == "person@example.com"


def test_user_starts_unverified_and_inactive() -> None:
    user = User.objects.create_user(email="new@example.com", password="pw-12345")
    assert user.email_verified_at is None
    assert user.is_active is False, "a registrant is inactive until they verify"


def test_password_is_hashed_not_stored() -> None:
    user = User.objects.create_user(email="a@example.com", password="pw-12345")
    assert user.password != "pw-12345"
    assert user.check_password("pw-12345") is True


def test_email_is_unique_case_insensitively() -> None:
    User.objects.create_user(email="dup@example.com", password="pw-12345")
    with pytest.raises(IntegrityError), transaction.atomic():
        User.objects.create_user(email="DUP@example.com", password="pw-12345")


def test_superuser_is_active_and_verified() -> None:
    admin = User.objects.create_superuser(email="admin@example.com", password="pw-12345")
    assert admin.is_staff is True
    assert admin.is_superuser is True
    assert admin.is_active is True, "an operator-created superuser can log in immediately"
