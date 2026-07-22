"""Wire shapes for the auth endpoints. These validate format, never policy.

Password strength is validated with Django's configured validators rather than
a hand-rolled rule here, so a product changes AUTH_PASSWORD_VALIDATORS and every
entry point follows.
"""

from __future__ import annotations

from typing import Any

from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import serializers


def _validate_password_strength(value: str) -> None:
    """Returns None, not the value: DRF field validators are called for their
    exception, and their return value is discarded."""
    try:
        validate_password(value)
    except DjangoValidationError as exc:
        raise serializers.ValidationError(list(exc.messages)) from exc


class UserSerializer(serializers.Serializer):
    """The public shape of the current user."""

    id = serializers.IntegerField(read_only=True)
    email = serializers.EmailField(read_only=True)
    is_verified = serializers.BooleanField(read_only=True)
    date_joined = serializers.DateTimeField(read_only=True)


class RegisterSerializer(serializers.Serializer):
    email = serializers.EmailField()
    password = serializers.CharField(write_only=True, validators=[_validate_password_strength])


class EmailSerializer(serializers.Serializer):
    email = serializers.EmailField()


class TokenSerializer(serializers.Serializer):
    token = serializers.CharField()


class LoginSerializer(serializers.Serializer):
    email = serializers.EmailField()
    password = serializers.CharField(write_only=True)


class ChangePasswordSerializer(serializers.Serializer):
    current_password = serializers.CharField(write_only=True)
    new_password = serializers.CharField(write_only=True, validators=[_validate_password_strength])


class ResetPasswordSerializer(serializers.Serializer):
    token = serializers.CharField()
    new_password = serializers.CharField(write_only=True, validators=[_validate_password_strength])


def user_payload(user: Any) -> dict[str, Any]:
    """Serialise a domain User for the wire."""
    return dict(
        UserSerializer(
            {
                "id": user.pk,
                "email": user.email,
                "is_verified": user.is_verified,
                "date_joined": user.date_joined,
            }
        ).data
    )
