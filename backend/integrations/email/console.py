"""An EmailSender that logs instead of delivering.

This is the development default because it makes verification and reset links
readable in `docker compose logs -f backend` without standing up a mail server,
and because a template that ships an SMTP default will eventually mail a real
stranger from someone's laptop.
"""

from __future__ import annotations

import logging

logger = logging.getLogger(__name__)


class ConsoleEmailSender:
    """Implements domains.accounts.ports.EmailSender."""

    def send(self, *, to: str, subject: str, body: str, html: str | None = None) -> None:
        # The HTML part is noted but not dumped: it is long, and the readable
        # text part is what a developer actually needs to click a link from.
        has_html = "with html alternative" if html is not None else "text only"
        logger.info("EMAIL to=%s subject=%s (%s)\n%s", to, subject, has_html, body)
