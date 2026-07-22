"""CSRF enforcement for cookie-authenticated endpoints.

DRF's APIView.as_view() is wrapped in csrf_exempt, which is correct for header
tokens and wrong for cookie sessions: the browser attaches an httpOnly cookie to
a cross-site request whether or not the page that triggered it is ours. Applying
csrf_protect to dispatch puts the check back exactly where it was removed.

Every unsafe endpoint in api/v1/auth/ inherits from CsrfProtectedAPIView. A view
that inherits plain APIView instead is a hole, not a shortcut.
"""

from __future__ import annotations

from django.utils.decorators import method_decorator
from django.views.decorators.csrf import csrf_protect
from rest_framework.views import APIView


@method_decorator(csrf_protect, name="dispatch")
class CsrfProtectedAPIView(APIView):
    """An APIView whose unsafe methods require a valid X-CSRFToken header."""
