"""Build and sign a Paystack webhook body and print it. Development and
testing only.

The Playwright billing e2e cannot call Paystack (there is no external network
in CI/dev), so it needs a genuinely-signed webhook delivery to POST at
`/api/v1/billing/webhook/paystack/` the same way Paystack itself would. This
command builds a realistic payload for a given subscription, computes the
HMAC-SHA512 signature over the exact raw body using `settings.PAYSTACK_SECRET_KEY`
— the same key and algorithm `integrations/paystack/signature.py` verifies
against — and prints `{"body": ..., "signature": ...}` as JSON so a caller can
POST `body` verbatim with `X-Paystack-Signature: signature`.

Mirrors `domains.accounts.management.commands.issue_verification_token`: a
management command rather than an API endpoint, reachable only by someone who
can already execute inside the container, and DEBUG-guarded as a second lock
on the same door.
"""

from __future__ import annotations

import hashlib
import hmac
import json
from typing import Any

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError, CommandParser

from domains.billing.models import Subscription


class Command(BaseCommand):
    help = "Print a signed Paystack webhook body for a subscription (DEBUG only)."

    def add_arguments(self, parser: CommandParser) -> None:
        parser.add_argument("--subscription", type=int, required=True, dest="subscription_id")
        parser.add_argument("--event", type=str, default="charge.success")
        parser.add_argument(
            "--reference",
            type=str,
            default=None,
            help="Provider reference to correlate with an existing pending Payment. "
            "Defaults to a synthetic one if omitted.",
        )

    def handle(self, *args: Any, **options: Any) -> None:
        if not settings.DEBUG:
            raise CommandError("emit_paystack_webhook is only available when DEBUG is true.")

        subscription_id = options["subscription_id"]
        event = str(options["event"])
        subscription = (
            Subscription.objects.filter(pk=subscription_id)
            .select_related("plan", "organization")
            .first()
        )
        if subscription is None:
            raise CommandError(f"No subscription with id {subscription_id}.")

        reference = options["reference"] or f"chk_{subscription.pk}_emitted"
        is_success = event == "charge.success"
        amount = subscription.plan.amount

        # event id derived deterministically from (reference, event) so the
        # same invocation always produces the same WebhookEvent identity,
        # matching how a real redelivery from Paystack replays the same id.
        event_id = int(hashlib.sha256(f"{reference}:{event}".encode()).hexdigest()[:12], 16)

        data: dict[str, Any] = {
            "id": event_id,
            "reference": reference,
            "amount": amount,
            "currency": subscription.plan.currency,
            "status": "success" if is_success else "failed",
            "gateway_response": "Successful" if is_success else "Declined",
            "metadata": {
                "organization_id": subscription.organization_id,
                "subscription_id": subscription.pk,
            },
            "customer": {"customer_code": "CUS_e2etest", "email": ""},
            "authorization": {
                "authorization_code": "AUTH_e2etest",
                "last4": "4242",
                "card_type": "visa",
                "exp_month": "12",
                "exp_year": "2030",
            },
        }
        payload = {"event": event, "data": data}
        body = json.dumps(payload)
        signature = hmac.new(
            settings.PAYSTACK_SECRET_KEY.encode(), body.encode(), hashlib.sha512
        ).hexdigest()

        # Single line of JSON on stdout so a caller can capture and parse it
        # without scraping log-style output.
        self.stdout.write(json.dumps({"body": body, "signature": signature}))
