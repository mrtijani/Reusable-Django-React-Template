"""Domain exceptions.

Services raise these; the delivery layer translates them to HTTP responses. The
domain never raises an HTTP exception itself.
"""


class AccountsError(Exception):
    """Base class for every accounts domain failure."""


class EmailAlreadyRegistered(AccountsError):
    pass


class InvalidToken(AccountsError):
    """Unknown, expired, or already-used token."""


class InvalidCredentials(AccountsError):
    pass


class EmailNotVerified(AccountsError):
    pass
