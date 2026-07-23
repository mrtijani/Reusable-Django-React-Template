"""Setting and clearing the session cookies.

One module owns every cookie attribute, so a flag cannot be right on login and
wrong on refresh. Nothing outside api/v1/auth/ writes these cookies.
"""

from __future__ import annotations

from django.conf import settings
from rest_framework.response import Response


def set_auth_cookies(response: Response, *, access: str, refresh: str) -> Response:
    """Attach both session cookies.

    httpOnly on both: JavaScript must not be able to read a token, which is the
    whole reason this application pays the CSRF cost.
    """
    response.set_cookie(
        settings.AUTH_COOKIE_ACCESS_NAME,
        access,
        max_age=int(settings.SIMPLE_JWT["ACCESS_TOKEN_LIFETIME"].total_seconds()),
        httponly=True,
        secure=settings.AUTH_COOKIE_SECURE,
        samesite=settings.AUTH_COOKIE_SAMESITE,
        domain=settings.AUTH_COOKIE_DOMAIN or None,
        path="/",
    )
    response.set_cookie(
        settings.AUTH_COOKIE_REFRESH_NAME,
        refresh,
        max_age=int(settings.SIMPLE_JWT["REFRESH_TOKEN_LIFETIME"].total_seconds()),
        httponly=True,
        secure=settings.AUTH_COOKIE_SECURE,
        samesite=settings.AUTH_COOKIE_SAMESITE,
        domain=settings.AUTH_COOKIE_DOMAIN or None,
        # Path-scoped, so the long-lived credential is not attached to every
        # ordinary API call.
        path=settings.AUTH_COOKIE_REFRESH_PATH,
    )
    return response


def clear_auth_cookies(response: Response) -> Response:
    """Remove both cookies, matching the path each was set with.

    A delete that omits the path silently fails to remove a path-scoped cookie,
    which is how "logout did not log me out" bugs happen.
    """
    response.delete_cookie(
        settings.AUTH_COOKIE_ACCESS_NAME,
        path="/",
        domain=settings.AUTH_COOKIE_DOMAIN or None,
        samesite=settings.AUTH_COOKIE_SAMESITE,
    )
    response.delete_cookie(
        settings.AUTH_COOKIE_REFRESH_NAME,
        path=settings.AUTH_COOKIE_REFRESH_PATH,
        domain=settings.AUTH_COOKIE_DOMAIN or None,
        samesite=settings.AUTH_COOKIE_SAMESITE,
    )
    return response
