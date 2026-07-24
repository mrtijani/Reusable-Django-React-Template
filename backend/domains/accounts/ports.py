"""Interfaces the accounts domain requires of the outside world.

The domain declares these; integrations/ implements them. That direction is the
whole point — it is what lets Phase 4 swap the email provider without touching a
single line of identity logic.
"""

from __future__ import annotations

import datetime as dt
from collections.abc import Callable
from typing import Protocol

Clock = Callable[[], dt.datetime]


class EmailSender(Protocol):
    """Delivers a message. Implementations live in integrations/email/.

    `html`, when given, is an alternative rendering of the same message, not a
    second message: adapters send one multipart email with `body` as the plain
    text part. It is optional so the identity emails, which are plain text, are
    unaffected.
    """

    def send(self, *, to: str, subject: str, body: str, html: str | None = None) -> None: ...
