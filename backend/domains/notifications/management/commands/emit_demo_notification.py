"""Emit a system announcement to one user. Development and testing only.

This exists so the Playwright flow can put a notification in someone's bell
without having to contrive a declined card. It is a management command rather
than an API endpoint deliberately: it is reachable only by someone who can
already execute inside the container, so it grants no new capability to a
network attacker. The DEBUG guard is a second lock on the same door.

Mirrors domains/accounts/.../issue_verification_token.py and
domains/billing/.../emit_paystack_webhook.py. Per sprint_history's Phase 3
technical-debt note, this family should not grow further — a third or fourth
test-only command means a real test-fixtures layer is overdue.

Like its two siblings, this command imports nothing from integrations/ or
tasks/. domains.notifications.services.emit() takes a
domains.notifications.ports.DeliveryQueue — any object with an
enqueue(*, delivery_id: int) method — so this file defines its own trivial
no-op implementation instead of importing the concrete Celery one. That is
honest rather than a workaround: catalogue.CATEGORIES[SYSTEM_ANNOUNCEMENT's
category].defaults has email=False, so in the default configuration emit()
creates no outbound delivery for this event at all and the queue is never
called — only the in-app Notification row is written, synchronously, by
emit() itself, which is the entire point of this command and what the
Playwright e2e asserts on. If a product enables email for that category, the
resulting PENDING delivery is not stranded: tasks.notifications.sweep_
stranded_deliveries recovers it within NOTIFY_DELIVERY_STALE_AFTER_MINUTES.
"""

from __future__ import annotations

from typing import Any

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError, CommandParser
from django.utils import timezone

from domains.accounts.models import User
from domains.notifications import catalogue, services


class _NullDeliveryQueue:
    """Satisfies ports.DeliveryQueue without scheduling anything.

    Never actually called for system.announcement in the default
    configuration (see module docstring) — this exists only so emit()'s
    signature is satisfied without reaching into integrations/.
    """

    def enqueue(self, *, delivery_id: int) -> None:
        raise AssertionError(
            "system.announcement defaults to in-app only; enqueue() should "
            "not be reachable from this command."
        )


class Command(BaseCommand):
    help = "Emit a demo system-announcement notification to a user (DEBUG only)."

    def add_arguments(self, parser: CommandParser) -> None:
        parser.add_argument("email", type=str)
        parser.add_argument("--title", type=str, default="Scheduled maintenance")
        parser.add_argument(
            "--body",
            type=str,
            default="The service will be briefly unavailable this weekend.",
        )

    def handle(self, *args: Any, **options: Any) -> None:
        if not settings.DEBUG:
            raise CommandError("emit_demo_notification is only available when DEBUG is true.")

        email = str(options["email"]).strip().lower()
        user = User.objects.filter(email=email).first()
        if user is None:
            raise CommandError(f"No account for {email}.")

        now = timezone.now()
        services.emit(
            event_type=catalogue.SYSTEM_ANNOUNCEMENT,
            recipients=[user],
            title=str(options["title"]),
            body=str(options["body"]),
            # Timestamped so repeated runs produce DISTINCT notifications — the
            # opposite of the billing keys, because each invocation here is a
            # genuinely new announcement, not a retry of the same one.
            key=f"demo-{int(now.timestamp())}",
            queue=_NullDeliveryQueue(),
            now=now,
        )
        self.stdout.write(f"Emitted a demo notification to {email}.")
