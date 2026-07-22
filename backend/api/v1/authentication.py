"""Reading the access token from a cookie instead of a header.

simplejwt's JWTAuthentication expects `Authorization: Bearer <token>`. That
requires JavaScript to hold the token, which means an XSS bug can exfiltrate a
session. Storing it in an httpOnly cookie removes that path, at the cost of
making CSRF protection mandatory — see api/v1/auth/csrf.py.

Only the token's *location* changes here. Signature verification, expiry, and
user lookup remain simplejwt's, which is the code that should own them.
"""

from __future__ import annotations

from typing import Any

from django.conf import settings
from rest_framework.request import Request
from rest_framework_simplejwt.authentication import JWTAuthentication


class CookieJWTAuthentication(JWTAuthentication):
    """Authenticate from the access cookie, ignoring the Authorization header.

    The header is deliberately not consulted as a fallback: accepting it would
    reopen the exact exfiltration path the cookie was chosen to close, and a
    fallback that is never exercised in the app is a fallback nobody notices is
    being abused.
    """

    def authenticate(self, request: Request) -> tuple[Any, Any] | None:
        raw_token = request.COOKIES.get(settings.AUTH_COOKIE_ACCESS_NAME)
        if not raw_token:
            # None, not an exception: an anonymous request to an AllowAny
            # endpoint is legitimate, and raising here would break it.
            return None

        validated_token = self.get_validated_token(raw_token.encode())
        return self.get_user(validated_token), validated_token
