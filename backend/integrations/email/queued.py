"""An EmailSender that hands the message to Celery instead of sending it.

Domain services take an EmailSender and call send(); they must not know whether
delivery is synchronous. This adapter is what the delivery layer injects, so a
slow or unreachable mail provider cannot make a registration request hang.

It resolves the task BY REGISTERED NAME from Celery's live registry rather than
importing `tasks.email.send_email_task` directly. api/ and tasks/ are declared
sibling layers that must not import one another; because api/ injects this
adapter, a direct import here would create the exact api -> integrations ->
tasks edge that contract forbids. A registry lookup is a runtime string lookup,
not an import, so the edge never exists — at the cost that a typo'd or renamed
task name fails at runtime instead of import time. See
integrations/tests/test_email.py, which asserts this string against Celery's
live task registry so that drift is caught by the test suite instead.

The lookup returns the bound Task object and we call `.delay()` on it, NOT
`current_app.send_task()`. That distinction is load-bearing: Celery's
`send_task` deliberately ignores `task_always_eager` (see `AlwaysEagerIgnored`
in celery/app/base.py), so under the test settings it would publish to the real
broker instead of running inline, and a test suite with no broker — or with the
wrong one — would fail confusingly. `Task.delay` routes through `apply_async`,
which honours the setting.
"""

from __future__ import annotations

from typing import Any

from celery import current_app

_SEND_EMAIL_TASK_NAME = "tasks.email.send_email"


def _resolve_task() -> Any:
    """Fetch the task object from Celery's registry, populating it if empty.

    config/celery.py autodiscovers task modules LAZILY: it connects the module
    list to the `import_modules` signal, which only fires when a process calls
    `loader.import_default_modules()`. Worker and beat processes do that at
    boot. The web process never does — and the web process is precisely where
    this adapter runs. So on a cold Django server the registry does not contain
    the task at all and a bare lookup raises KeyError on the first registration.

    `send_task` did not have this problem because it publishes a bare message
    without needing the task locally, but it also ignored task_always_eager.
    Importing the default modules on the miss keeps both properties: the lookup
    is still a runtime string resolution rather than an import statement, so the
    api -> integrations -> tasks edge the layer contract forbids never appears.
    Only the first call pays the cost; afterwards the registry is warm.
    """
    try:
        return current_app.tasks[_SEND_EMAIL_TASK_NAME]
    except KeyError:
        current_app.loader.import_default_modules()
        return current_app.tasks[_SEND_EMAIL_TASK_NAME]


class QueuedEmailSender:
    """Implements domains.accounts.ports.EmailSender."""

    def send(self, *, to: str, subject: str, body: str, html: str | None = None) -> None:
        _resolve_task().delay(to=to, subject=subject, body=body, html=html)
