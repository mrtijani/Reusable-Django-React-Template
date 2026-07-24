"""An EmailSender backed by Django's configured mail backend.

Django's own EMAIL_BACKEND setting decides the transport; this class only
adapts the domain's port to it. Swapping to a provider SDK adapter changes this
file and no identity or notification flow, which is the entire point of the port.
"""

from __future__ import annotations

from django.conf import settings
from django.core.mail import EmailMultiAlternatives, send_mail


class SmtpEmailSender:
    """Implements domains.accounts.ports.EmailSender."""

    def send(self, *, to: str, subject: str, body: str, html: str | None = None) -> None:
        # fail_silently=False on purpose: a swallowed delivery failure is a user
        # who never receives their verification link and a log that says nothing.
        if html is None:
            send_mail(
                subject=subject,
                message=body,
                from_email=settings.DEFAULT_FROM_EMAIL,
                recipient_list=[to],
                fail_silently=False,
            )
            return

        # Multipart: `body` is the text/plain part and `html` the alternative,
        # so a text-only client still gets a readable message.
        message = EmailMultiAlternatives(
            subject=subject,
            body=body,
            from_email=settings.DEFAULT_FROM_EMAIL,
            to=[to],
        )
        message.attach_alternative(html, "text/html")
        message.send(fail_silently=False)
