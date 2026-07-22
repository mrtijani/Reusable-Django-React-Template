"""Rate limits for the endpoints an attacker gets paid to hammer.

Two keys, not one. Throttling by IP alone lets a botnet spread a credential
stuffing run across thousands of addresses; throttling by email alone lets one
host walk an address list. Both classes are applied to each endpoint, so a
request must clear both to proceed.

Rates live in REST_FRAMEWORK["DEFAULT_THROTTLE_RATES"] so an operator can tune
them without a code change.
"""

from __future__ import annotations

from typing import Any

from rest_framework.request import Request
from rest_framework.throttling import SimpleRateThrottle


class IpThrottle(SimpleRateThrottle):
    """Throttle by client address."""

    def get_cache_key(self, request: Request, view: Any) -> str | None:
        return self.cache_format % {"scope": self.scope, "ident": self.get_ident(request)}


class EmailThrottle(SimpleRateThrottle):
    """Throttle by the email address in the request body.

    A request with no email is not throttled here — it is still covered by the
    paired IP throttle, and a missing email fails validation anyway.
    """

    def get_cache_key(self, request: Request, view: Any) -> str | None:
        data = request.data if isinstance(request.data, dict) else {}
        email = str(data.get("email", "")).strip().lower()
        if not email:
            return None
        return self.cache_format % {"scope": self.scope, "ident": email}


class LoginIpThrottle(IpThrottle):
    scope = "login_ip"


class LoginEmailThrottle(EmailThrottle):
    scope = "login_email"


class RegisterIpThrottle(IpThrottle):
    scope = "register_ip"


class RegisterEmailThrottle(EmailThrottle):
    scope = "register_email"


class PasswordResetIpThrottle(IpThrottle):
    scope = "password_reset_ip"


class PasswordResetEmailThrottle(EmailThrottle):
    scope = "password_reset_email"


class VerificationIpThrottle(IpThrottle):
    scope = "verification_ip"


class VerificationEmailThrottle(EmailThrottle):
    scope = "verification_email"
