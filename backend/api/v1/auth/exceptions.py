"""Domain failures, expressed as HTTP.

The domain raises AccountsError subclasses and knows nothing about status
codes. This module is the entire mapping, in one place, so the choice of code
for each failure is reviewable rather than scattered across views.
"""

from __future__ import annotations

from rest_framework import status

from api.v1.errors import CodedAPIException


class EmailAlreadyRegisteredError(CodedAPIException):
    status_code = status.HTTP_409_CONFLICT
    default_detail = "That email address is already registered."
    default_code = "email_already_registered"


class InvalidTokenError(CodedAPIException):
    status_code = status.HTTP_400_BAD_REQUEST
    default_detail = "That link is invalid, expired, or has already been used."
    default_code = "invalid_token"


class InvalidCredentialsError(CodedAPIException):
    status_code = status.HTTP_401_UNAUTHORIZED
    default_detail = "Invalid email or password."
    default_code = "invalid_credentials"


class EmailNotVerifiedError(CodedAPIException):
    # 403, not 401: the credentials were correct. Retrying them will not help;
    # the user needs to be told to check their inbox.
    status_code = status.HTTP_403_FORBIDDEN
    default_detail = "Confirm your email address before signing in."
    default_code = "email_not_verified"


class InvalidRefreshTokenError(CodedAPIException):
    status_code = status.HTTP_401_UNAUTHORIZED
    default_detail = "That session has expired. Sign in again."
    default_code = "invalid_token"


class WrongCurrentPasswordError(CodedAPIException):
    # 400, not 401: the caller's session is valid. Only the field they typed is
    # wrong, and a 401 would send the frontend off to refresh its tokens over a
    # form validation failure.
    status_code = status.HTTP_400_BAD_REQUEST
    default_detail = "Current password is incorrect."
    default_code = "invalid_credentials"
