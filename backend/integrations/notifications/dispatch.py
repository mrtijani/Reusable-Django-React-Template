"""The delivery-layer seam for emitting notification events.

Lives in integrations/ rather than tasks/ because BOTH api/ and tasks/ emit
events, and the import contract forbids api -> tasks. api -> integrations and
tasks -> integrations are both legal, so one helper serves both.

It needs no import of tasks/ at all: emit() is handed a CeleryDeliveryQueue,
which resolves the delivery task by NAME from Celery's registry. So the
forbidden edge never exists — rather than existing and being hidden from the
linter, which AGENTS.md records being rejected in Phase 1 and again in Phase 2.
"""

from __future__ import annotations

from collections.abc import Sequence

from django.utils import timezone

from domains.accounts.models import User
from domains.notifications import services as notification_services
from domains.organizations.models import Membership, Organization
from domains.organizations.services import OWNER

from .queue import CeleryDeliveryQueue


def org_owner_user(organization: Organization) -> User | None:
    """The organization's active Owner, or None.

    A scheduled task has no authenticated caller to notify, so it reaches for the
    owner membership instead. Mirrors tasks/billing.py::_org_owner_email, which
    still exists and still returns an ADDRESS — the payment gateway needs the
    string, this needs the User. Two helpers, one lookup, neither breaking the
    other.
    """
    membership = (
        Membership.objects.filter(
            organization=organization, role__name=OWNER, status=Membership.Status.ACTIVE
        )
        .select_related("user")
        .first()
    )
    return membership.user if membership else None


def dispatch_event(
    *,
    event_type: str,
    recipients: Sequence[User],
    title: str,
    key: str,
    body: str = "",
    data: dict[str, object] | None = None,
    organization: Organization | None = None,
) -> None:
    """Emit an event, supplying the infrastructure the domain refuses to import.

    This is the delivery-layer seam: domains/notifications/services.emit takes a
    DeliveryQueue and a clock as arguments precisely so it never imports celery
    or reads the wall clock itself. Every emitter in api/ and tasks/ goes through
    this function rather than calling emit directly, so there is one place the
    queue is injected.
    """
    if not recipients:
        return

    notification_services.emit(
        event_type=event_type,
        recipients=recipients,
        title=title,
        body=body,
        data=dict(data or {}),
        organization=organization,
        key=key,
        queue=CeleryDeliveryQueue(),
        now=timezone.now(),
    )
