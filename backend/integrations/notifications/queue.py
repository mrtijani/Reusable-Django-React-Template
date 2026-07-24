"""A DeliveryQueue that hands outbound deliveries to Celery.

domains/notifications/services.emit() takes a DeliveryQueue and calls enqueue();
it must not know that Celery exists — the layering contract forbids a domain
importing celery at all.

The task is resolved BY REGISTERED NAME from Celery's live registry rather than
by importing `tasks.notifications.deliver_notification`. api/ and tasks/ are
sibling layers that must not import one another; because api/ injects this
adapter, a direct import here would create the exact api -> integrations ->
tasks edge that contract forbids. A registry lookup is a runtime string lookup,
not an import, so the edge never exists — at the cost that a renamed task fails
at runtime instead of import time. test_notification_queue.py asserts the string
against the live registry so that drift is caught by the suite instead.

The lookup returns the bound Task and we call `.delay()`, NOT
`current_app.send_task()`: send_task deliberately ignores task_always_eager (see
AlwaysEagerIgnored in celery/app/base.py), so under the test settings it would
publish to a real broker instead of running inline. This mirrors
integrations/email/queued.py exactly; see its docstring for the full reasoning.
"""

from __future__ import annotations

from typing import Any

from celery import current_app

_DELIVER_TASK_NAME = "tasks.notifications.deliver_notification"


def _resolve_task() -> Any:
    """Fetch the task from Celery's registry, populating it on a miss.

    config/celery.py autodiscovers task modules lazily, and the web process —
    which is where this adapter runs when an API request emits an event — never
    triggers that discovery. So on a cold Django server the registry does not
    contain the task and a bare lookup raises KeyError. Importing the default
    modules on the miss keeps the lookup a runtime string resolution rather than
    an import statement, so the forbidden edge still never appears. Only the
    first call pays the cost.
    """
    try:
        return current_app.tasks[_DELIVER_TASK_NAME]
    except KeyError:
        current_app.loader.import_default_modules()
        return current_app.tasks[_DELIVER_TASK_NAME]


class CeleryDeliveryQueue:
    """Implements domains.notifications.ports.DeliveryQueue."""

    def enqueue(self, *, delivery_id: int) -> None:
        _resolve_task().delay(delivery_id=delivery_id)
