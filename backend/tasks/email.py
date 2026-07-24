"""Mail delivery, off the request path.

This task is deliberately thin: it resolves the adapter and delegates. There is
no business rule here about who gets mail or what it says — that lives in
domains/accounts/services.py, which decided before the message was ever queued.
"""

from __future__ import annotations

import logging
from typing import Any

from celery import shared_task

from integrations.email import get_email_sender

logger = logging.getLogger(__name__)


@shared_task(
    bind=True,
    name="tasks.email.send_email",
    autoretry_for=(Exception,),
    retry_backoff=True,
    retry_backoff_max=600,
    retry_jitter=True,
    max_retries=5,
)
def send_email_task(self: Any, to: str, subject: str, body: str, html: str | None = None) -> None:
    """Deliver one message through the configured adapter.

    `self` is annotated Any because celery ships no py.typed marker and the
    bound task type cannot be named honestly here — the same compromise
    integrations/probes.py makes for `app.control`.

    The exception is logged and re-raised rather than absorbed. Re-raising is
    what marks the task FAILED in the result backend and what lets autoretry
    fire; absorbing it would make a mail outage invisible.

    `html` defaults to None so messages queued by an older worker during a
    rolling deploy — which carry no html kwarg at all — still execute.
    """
    try:
        get_email_sender().send(to=to, subject=subject, body=body, html=html)
    except Exception as exc:
        logger.error(
            "email delivery failed: to=%s subject=%s attempt=%s error=%s",
            to,
            subject,
            self.request.retries,
            exc,
        )
        raise
