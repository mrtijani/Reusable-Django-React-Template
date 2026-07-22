"""An EmailSender that hands the message to Celery instead of sending it.

Domain services take an EmailSender and call send(); they must not know whether
delivery is synchronous. This adapter is what the delivery layer injects, so a
slow or unreachable mail provider cannot make a registration request hang.

It dispatches the task BY REGISTERED NAME through `current_app.send_task`
rather than importing `tasks.email.send_email_task` directly. api/ and tasks/
are declared sibling layers that must not import one another; because api/
injects this adapter, a direct import here would create the exact
api -> integrations -> tasks edge that contract forbids. Dispatching by name
keeps the edge from existing at all, at the cost that a typo'd or renamed task
name would now fail at runtime instead of import time — see
integrations/tests/test_email.py, which asserts this string against Celery's
live task registry so that drift is caught by the test suite instead.
"""

from __future__ import annotations

from celery import current_app

_SEND_EMAIL_TASK_NAME = "tasks.email.send_email"


class QueuedEmailSender:
    """Implements domains.accounts.ports.EmailSender."""

    def send(self, *, to: str, subject: str, body: str) -> None:
        current_app.send_task(
            _SEND_EMAIL_TASK_NAME,
            kwargs={"to": to, "subject": subject, "body": body},
        )
