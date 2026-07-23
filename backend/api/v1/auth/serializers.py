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

from domains.organizations.models import Membership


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


def user_payload(
    user: Any, *, organization: Any = None, permissions: frozenset[str] | None = None
) -> dict[str, Any]:
    """Serialise a domain User, plus the organization context of this session.

    The permissions list is a UX convenience for hiding controls. Every
    org-scoped endpoint independently re-derives permissions through
    HasOrgPermission — nothing is trusted because it appeared in this payload.
    """
    memberships = (
        Membership.objects.filter(user=user, status=Membership.Status.ACTIVE)
        .select_related("organization", "role")
        .order_by("organization__name")
    )
    return {
        "id": user.pk,
        "email": user.email,
        "is_verified": user.is_verified,
        "date_joined": user.date_joined,
        "memberships": [
            {
                "slug": m.organization.slug,
                "name": m.organization.name,
                "role": m.role.name,
            }
            for m in memberships
        ],
        "active_organization": (
            None if organization is None else {"slug": organization.slug, "name": organization.name}
        ),
        "permissions": sorted(permissions or frozenset()),
    }
