"""Create (or reuse) a minimal, no-trial plan for e2e/manual testing.

The billing Playwright spec needs one real, active, public Plan to subscribe
to. `trial_days=0` is deliberate: it makes `start_checkout` create the
subscription straight into INCOMPLETE (not TRIALING), so the checkout charges
the plan's full amount immediately and a single `charge.success` webhook is
enough to observe activation — the same path a real non-trial subscriber
takes.

Idempotent by slug, so re-running the seed (fresh e2e run against an already-
seeded stack) is a no-op rather than an IntegrityError.
"""

from __future__ import annotations

from typing import Any

from django.core.management.base import BaseCommand, CommandParser

from domains.billing.models import Plan

DEMO_SLUG = "e2e-demo"


class Command(BaseCommand):
    help = "Create the e2e demo plan (idempotent by slug)."

    def add_arguments(self, parser: CommandParser) -> None:
        parser.add_argument("--slug", type=str, default=DEMO_SLUG)

    def handle(self, *args: Any, **options: Any) -> None:
        slug = str(options["slug"])
        plan, _ = Plan.objects.get_or_create(
            slug=slug,
            defaults={
                "group": slug,
                "name": "E2E Demo",
                "description": "Seeded for automated end-to-end testing.",
                "interval": Plan.Interval.MONTHLY,
                "amount": 500000,
                "currency": "NGN",
                "trial_days": 0,
                "is_active": True,
                "is_public": True,
            },
        )
        # Bare slug on stdout so a caller can capture it without parsing.
        self.stdout.write(plan.slug)
