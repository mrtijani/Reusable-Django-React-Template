"""Celery application.

Task modules live in tasks/ and must stay thin — they orchestrate by calling
into domains/, exactly as API views do. Business logic in a task body is the
same violation as business logic in a view.
"""

import os

from celery import Celery

# Fail safe, not open: celery.py is a PRODUCTION entry point (the worker and
# beat processes). Defaulting to dev here means a misconfigured deployment
# silently runs with DEBUG=True. Defaulting to prod means it refuses to start
# without real secrets. Local development goes through manage.py, which
# defaults to dev.
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings.prod")

app = Celery("app")

# All Celery settings are read from Django settings under the CELERY_ prefix.
app.config_from_object("django.conf:settings", namespace="CELERY")


def _task_module_names() -> list[str]:
    """Return the dotted name of every submodule of tasks/ (excluding tests/).

    This is passed to autodiscover_tasks as its `packages` argument, which
    Celery accepts as a CALLABLE specifically so it can be evaluated lazily:
    with the default force=False, autodiscover_tasks only connects this
    function to the `import_modules` signal instead of calling it, and that
    signal is only sent when something calls
    `app.loader.import_default_modules()` — which real worker, beat, and
    `celery` CLI processes do once at startup. That means `import
    config.celery` never imports tasks/demo.py or any other task module as a
    side effect; the module list is only computed, and the modules only
    imported, when a real Celery process actually boots (see
    tasks/tests/test_discovery.py, which reproduces that boot step
    explicitly to test this honestly). The import of `tasks` itself is
    deferred to inside this function for the same reason: nothing at module
    scope touches tasks/.

    Walking the package with pkgutil (instead of a hand-maintained list)
    means a future tasks/billing.py is discovered automatically, with
    nothing to keep in sync.
    """
    import importlib
    import pkgutil

    tasks_package = importlib.import_module("tasks")
    return [
        f"tasks.{module_info.name}"
        for module_info in pkgutil.iter_modules(tasks_package.__path__)
        if module_info.name != "tests"
    ]


# related_name=None tells Celery to import exactly the dotted module names
# returned by _task_module_names() rather than looking for a submodule named
# `related_name` inside each of them. celery-types (the third-party stub
# package) types `related_name` as `str`, not `str | None`, even though
# Celery's real implementation explicitly supports and documents `None`
# here (see tasks/tests/test_discovery.py, which exercises this at runtime) —
# a stub-accuracy gap, not a bug in this call.
app.autodiscover_tasks(_task_module_names, related_name=None)  # type: ignore[arg-type]

app.conf.beat_schedule = {
    "heartbeat-every-minute": {
        "task": "tasks.demo.heartbeat",
        "schedule": 60.0,
    },
    "billing-renew-due-subscriptions": {
        "task": "tasks.billing.renew_due_subscriptions",
        "schedule": 3600.0,
    },
    "billing-end-trials": {
        "task": "tasks.billing.end_trials",
        "schedule": 3600.0,
    },
    "billing-expire-past-due-subscriptions": {
        "task": "tasks.billing.expire_past_due_subscriptions",
        "schedule": 3600.0,
    },
    "billing-reconcile-pending-payments": {
        "task": "tasks.billing.reconcile_pending_payments",
        "schedule": 900.0,
    },
    "notifications-send-renewal-reminders": {
        "task": "tasks.notifications.send_renewal_reminders",
        # Daily. The dedup key is per renewal PERIOD, not per run, so a subscription
        # inside a multi-day lead window is reminded exactly once regardless.
        "schedule": 86400.0,
    },
    "notifications-sweep-stranded-deliveries": {
        "task": "tasks.notifications.sweep_stranded_deliveries",
        "schedule": 900.0,
    },
}
