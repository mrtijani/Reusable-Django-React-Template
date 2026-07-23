"""An EmailSender backed by Django's configured mail backend.

Django's own EMAIL_BACKEND setting decides the transport; this class only
adapts the domain's port to it. Phase 4 replaces this file with a provider SDK
adapter and no identity flow changes, which is the entire point of the port.
"""

from __future__ import annotations

from django.conf import settings
from django.core.mail import send_mail


class SmtpEmailSender:
    """Implements domains.accounts.ports.EmailSender."""

    def send(self, *, to: str, subject: str, body: str) -> None:
        # fail_silently=False on purpose: a swallowed delivery failure is a user
        # who never receives their verification link and a log that says nothing.
        send_mail(
            subject=subject,
            message=body,
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=[to],
            fail_silently=False,
        )
