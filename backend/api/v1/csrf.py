"""CSRF enforcement for cookie-authenticated endpoints.

DRF's APIView.as_view() is wrapped in csrf_exempt, which is correct for header
tokens and wrong for cookie sessions: the browser attaches an httpOnly cookie to
a cross-site request whether or not the page that triggered it is ours. Applying
csrf_protect to dispatch puts the check back exactly where it was removed.

Every unsafe endpoint in api/v1/ inherits from one of these. A view that
inherits plain APIView or GenericAPIView instead is a hole, not a shortcut.

This module sits at api/v1/ rather than inside api/v1/auth/ because the rule is
not about authentication endpoints — it is about every endpoint reached with the
access cookie, which as of the organizations endpoints is most of the API.
"""

from __future__ import annotations

from django.utils.decorators import method_decorator
from django.views.decorators.csrf import csrf_protect
from rest_framework.generics import GenericAPIView
from rest_framework.views import APIView


@method_decorator(csrf_protect, name="dispatch")
class CsrfProtectedAPIView(APIView):
    """An APIView whose unsafe methods require a valid X-CSRFToken header."""


@method_decorator(csrf_protect, name="dispatch")
class CsrfProtectedGenericAPIView(GenericAPIView):
    """The same guarantee for views that need DRF's pagination helpers.

    GenericAPIView is used only for `paginate_queryset`/`get_paginated_response`;
    it carries the same csrf_exempt wrapper as APIView, so it needs the same
    treatment. The decorator is repeated rather than factored into a shared
    mixin because method_decorator has to be applied to the class whose
    `dispatch` is actually being wrapped.
    """
