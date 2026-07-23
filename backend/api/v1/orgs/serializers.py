"""Wire shapes for the org endpoints. They shape data; they decide nothing.

Plain Serializers rather than ModelSerializers on purpose: the response payloads
are assembled from more than one model (a membership plus its role plus that
role's grants), and a ModelSerializer would tempt the next person to widen the
response by adding a model field rather than by deciding what the API publishes.
"""

from __future__ import annotations

from rest_framework import serializers


class PermissionSerializer(serializers.Serializer):
    permission = serializers.CharField()
    # `label` is also the name of Field's own human-readable-name argument, so
    # declaring a field called `label` looks to a type checker like overwriting
    # that attribute with a Field. DRF's metaclass collects declared fields
    # before the attribute is ever read as a label, so this is correct at
    # runtime; the field name is part of the published contract and is not worth
    # renaming to satisfy the annotation.
    label = serializers.CharField()  # type: ignore[assignment]


class RoleSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    name = serializers.CharField()
    description = serializers.CharField()
    is_system = serializers.BooleanField()
    permissions = serializers.ListField(child=serializers.CharField())


class OrganizationSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    name = serializers.CharField()
    slug = serializers.CharField()
    created_at = serializers.DateTimeField()
    permissions = serializers.ListField(child=serializers.CharField())


class MemberSerializer(serializers.Serializer):
    user_id = serializers.IntegerField()
    email = serializers.EmailField()
    status = serializers.CharField()
    joined_at = serializers.DateTimeField(allow_null=True)
    role = RoleSerializer()


class InvitationSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    email = serializers.EmailField()
    expires_at = serializers.DateTimeField()
    role = RoleSerializer()


class CreateOrganizationSerializer(serializers.Serializer):
    name = serializers.CharField(max_length=200)


class InviteMemberSerializer(serializers.Serializer):
    email = serializers.EmailField()
    role_id = serializers.IntegerField()


class AssignRoleSerializer(serializers.Serializer):
    role_id = serializers.IntegerField()


class CreateRoleSerializer(serializers.Serializer):
    name = serializers.CharField(max_length=100)
    description = serializers.CharField(required=False, allow_blank=True, default="")
    permissions = serializers.ListField(child=serializers.CharField(), allow_empty=True)


class UpdateRoleSerializer(serializers.Serializer):
    # No `name`: renaming is not offered yet, and accepting a field the service
    # ignores would be a silent no-op for the caller.
    permissions = serializers.ListField(child=serializers.CharField(), allow_empty=True)
