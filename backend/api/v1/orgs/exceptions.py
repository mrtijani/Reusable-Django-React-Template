"""Organizations failures, expressed as HTTP.

The same arrangement as api/v1/auth/exceptions.py: the domain raises its own
errors and knows nothing about status codes, and this module is the entire
mapping, in one place, so every choice is reviewable side by side.

Two conventions hold here.

409, not 400, for the state conflicts. The request is well-formed and the caller
is authorized; the refusal is about the state of the organization. A client
needs that distinction to explain the refusal to a human — "fix your input" and
"promote someone else first" are different instructions.

The `default_detail` is always what reaches the client — the domain's own
message never is. Domain messages are diagnostic: they name slugs, role names,
and, in InvalidInvitation's case, *which* of unknown / expired / already-accepted
/ wrong-recipient occurred. Forwarding that last one would turn the endpoint into
an oracle for probing which invitation links are live, which is precisely what
the uniform exception type in domains/organizations/services.py exists to
prevent.
"""

from __future__ import annotations

from rest_framework import status

from api.v1.errors import CodedAPIException


class LastOwnerRemovalError(CodedAPIException):
    status_code = status.HTTP_409_CONFLICT
    default_detail = "An organization must always have at least one active Owner."
    default_code = "last_owner_removal"


class SystemRoleImmutableError(CodedAPIException):
    status_code = status.HTTP_409_CONFLICT
    default_detail = "Built-in roles cannot be changed or deleted."
    default_code = "system_role_immutable"


class RoleInUseError(CodedAPIException):
    status_code = status.HTTP_409_CONFLICT
    default_detail = "That role is still assigned to at least one member."
    default_code = "role_in_use"


class AlreadyAMemberError(CodedAPIException):
    status_code = status.HTTP_409_CONFLICT
    default_detail = "That person is already a member of this organization."
    default_code = "already_a_member"


class InvalidInvitationError(CodedAPIException):
    # Deliberately one message for every cause. See the module docstring.
    status_code = status.HTTP_400_BAD_REQUEST
    default_detail = "That invitation is invalid, expired, or has already been used."
    default_code = "invalid_invitation"


class NotAMemberError(CodedAPIException):
    # 404, not 403: the caller is authorized to manage members here. The subject
    # of the request simply is not one.
    status_code = status.HTTP_404_NOT_FOUND
    default_detail = "That person is not a member of this organization."
    default_code = "not_a_member"


class UnknownPermissionError(CodedAPIException):
    status_code = status.HTTP_400_BAD_REQUEST
    default_detail = "The request referenced a permission that does not exist."
    default_code = "unknown_permission"
