"""The delivery queue is the seam that keeps `celery` out of domains/.

It resolves the task by NAME rather than importing it, for exactly the reason
integrations/email/queued.py does: api/ injects this adapter, so a direct import
would create the api -> integrations -> tasks edge the layer contract forbids.
"""

from __future__ import annotations

from unittest import mock

import pytest

from config.celery import app as celery_app
from integrations.notifications.queue import _DELIVER_TASK_NAME, CeleryDeliveryQueue


def test_enqueue_dispatches_the_delivery_id_to_the_task() -> None:
    task = mock.MagicMock()
    with mock.patch.dict(celery_app.tasks, {_DELIVER_TASK_NAME: task}):
        CeleryDeliveryQueue().enqueue(delivery_id=7)

    task.delay.assert_called_once_with(delivery_id=7)


@pytest.mark.xfail(strict=True, reason="tasks/notifications.py arrives in Task 8")
def test_the_task_name_it_dispatches_by_is_actually_registered() -> None:
    # Dispatching by name trades away the import-time guarantee that the task
    # exists. This restores an equivalent guarantee at test time: the name must
    # resolve in Celery's own live registry, not merely match a literal here.
    assert _DELIVER_TASK_NAME in celery_app.tasks
