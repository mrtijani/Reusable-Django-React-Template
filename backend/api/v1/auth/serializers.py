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

from domains.accounts.models import User
from domains.organizations import services as org_services
from domains.organizations.models import Organization


def _validate_password_strength(value: str) -> None:
    """Returns None, not the value: DRF field validators are called for their
    exception, and their return value is discarded."""
    try:
        validate_password(value)
    except DjangoValidationError as exc:
        raise serializers.ValidationError(list(exc.messages)) from exc


class RegisterSerializer(serializers.Serializer):
    email = serializers.EmailField()
    password = serializers.CharField(write_only=True, validators=[_validate_password_strength])
    # All three required: the registrant's name and their organization's name
    # are collected up front now (see registration.py), not auto-derived.
    # trim_whitespace + min_length=1 rejects " " as well as "", which a bare
    # `required=True` would accept.
    first_name = serializers.CharField(max_length=150, trim_whitespace=True, min_length=1)
    last_name = serializers.CharField(max_length=150, trim_whitespace=True, min_length=1)
    organization_name = serializers.CharField(max_length=200, trim_whitespace=True, min_length=1)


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
    user: User,
    *,
    organization: Organization | None = None,
    permissions: frozenset[str] | None = None,
) -> dict[str, Any]:
    """Serialise a domain User, plus the organization context of this session.

    The permissions list is a UX convenience for hiding controls. Every
    org-scoped endpoint independently re-derives permissions through
    HasOrgPermission — nothing is trusted because it appeared in this payload.
    """
    memberships = org_services.active_memberships(user=user)
    return {
        "id": user.pk,
        "email": user.email,
        "first_name": user.first_name,
        "last_name": user.last_name,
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
