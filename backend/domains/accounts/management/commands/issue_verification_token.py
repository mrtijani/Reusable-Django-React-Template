"""Issue a verification token and print it. Development and testing only.

Tokens are stored hashed, so the token that was emailed cannot be recovered.
This command issues a NEW one instead. It is the supported way for the
Playwright flow to complete verification without scraping the console email
adapter's log output.

This is a management command rather than an API endpoint deliberately: it is
reachable only by someone who can already execute inside the container, so it
grants no new capability to a network attacker. The DEBUG guard is a second
lock on the same door.
"""

from __future__ import annotations

from typing import Any

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError, CommandParser
from django.utils import timezone

from domains.accounts import services, tokens
from domains.accounts.models import EmailVerificationToken, User


class Command(BaseCommand):
    help = "Issue and print an email-verification token for an address (DEBUG only)."

    def add_arguments(self, parser: CommandParser) -> None:
        parser.add_argument("email", type=str)

    def handle(self, *args: Any, **options: Any) -> None:
        if not settings.DEBUG:
            raise CommandError("issue_verification_token is only available when DEBUG is true.")

        email = str(options["email"]).strip().lower()
        user = User.objects.filter(email=email).first()
        if user is None:
            raise CommandError(f"No account for {email}.")

        _, raw_token = tokens.issue(
            EmailVerificationToken,
            user=user,
            lifetime=services.VERIFICATION_LIFETIME,
            now=timezone.now(),
        )
        # Bare token on stdout so a caller can capture it without parsing.
        self.stdout.write(raw_token)
