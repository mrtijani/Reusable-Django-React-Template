"""Domain exceptions.

Services raise these; the delivery layer translates them to HTTP responses. The
domain never raises an HTTP exception itself, which is what lets these same
rules hold when the caller is a management command or the Django admin.
"""


class OrganizationsError(Exception):
    """Base class for every organizations domain failure."""


class LastOwnerRemoval(OrganizationsError):
    """Refused: the organization would be left with no active Owner."""


class SystemRoleImmutable(OrganizationsError):
    """Refused: seeded roles cannot be edited or deleted."""


class RoleInUse(OrganizationsError):
    """Refused: the role is still assigned to at least one member."""


class NotAMember(OrganizationsError):
    """The user has no membership in this organization."""


class AlreadyAMember(OrganizationsError):
    """The user already has an active membership in this organization."""


class InvalidInvitation(OrganizationsError):
    """Unknown, expired, revoked, already-accepted, or mis-addressed invitation."""
