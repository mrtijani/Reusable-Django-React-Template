"""Fakes shared by the accounts domain tests.

Business logic is tested through the domain with fakes, never through the API.
"""

from __future__ import annotations

import dataclasses
import datetime as dt


@dataclasses.dataclass
class SentEmail:
    to: str
    subject: str
    body: str
    html: str | None = None


class FakeEmailSender:
    """Records messages instead of sending them. Satisfies ports.EmailSender."""

    def __init__(self) -> None:
        self.sent: list[SentEmail] = []

    def send(self, *, to: str, subject: str, body: str, html: str | None = None) -> None:
        self.sent.append(SentEmail(to=to, subject=subject, body=body, html=html))

    @property
    def last(self) -> SentEmail:
        assert self.sent, "expected an email to have been sent"
        return self.sent[-1]


T0 = dt.datetime(2026, 1, 1, 12, 0, tzinfo=dt.UTC)
