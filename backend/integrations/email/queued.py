"""An EmailSender that hands the message to Celery instead of sending it.

Domain services take an EmailSender and call send(); they must not know whether
delivery is synchronous. This adapter is what the delivery layer injects, so a
slow or unreachable mail provider cannot make a registration request hang.

It lives in integrations/ rather than tasks/ because it is an adapter for a
domain-declared port, and because api/ and tasks/ are sibling layers that do not
import one another.
"""

from __future__ import annotations

from tasks.email import send_email_task


class QueuedEmailSender:
    """Implements domains.accounts.ports.EmailSender."""

    def send(self, *, to: str, subject: str, body: str) -> None:
        send_email_task.delay(to=to, subject=subject, body=body)
