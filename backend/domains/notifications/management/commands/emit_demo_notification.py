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

Unlike its two siblings, this command must inject the concrete
CeleryDeliveryQueue itself rather than receiving one from api/ or tasks/: it
schedules background delivery, and Django only discovers management commands
inside an *installed app's own* management/commands/ package, so it cannot be
relocated to the delivery layer the way a normal emitter is. That single
import of integrations/ is declared as a narrow, visible exception in
backend/pyproject.toml's import-linter contract (see the comment there) rather
than silenced or hidden from the checker.
"""

from __future__ import annotations

from typing import Any

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError, CommandParser
from django.utils import timezone

from domains.accounts.models import User
from domains.notifications import catalogue, services
from integrations.notifications import CeleryDeliveryQueue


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
            queue=CeleryDeliveryQueue(),
            now=now,
        )
        self.stdout.write(f"Emitted a demo notification to {email}.")
