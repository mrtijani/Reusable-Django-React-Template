"""Celery application.

Task modules live in tasks/ and must stay thin — they orchestrate by calling
into domains/, exactly as API views do. Business logic in a task body is the
same violation as business logic in a view.
"""

import importlib
import os
import pkgutil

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


def _import_all_task_modules() -> None:
    """Import every submodule of tasks/ so its @shared_task functions register.

    app.autodiscover_tasks(..., related_name=X) only ever looks for a
    submodule literally named X in each package — it does not discover new
    task modules on its own. That means adding tasks/billing.py later would
    silently never be registered unless someone remembered to update a name
    or a list by hand. Walking the package with pkgutil instead means every
    submodule is found automatically, with nothing to keep in sync.

    tasks_package is loaded via importlib.import_module (a string lookup)
    rather than a top-level `import tasks` statement so that this module does
    not gain a static dependency on tasks/ — config/ must stay layered above
    tasks/ and domains/ per the import-linter contracts in pyproject.toml,
    and this discovery step is the one legitimate runtime-only exception.
    """
    tasks_package = importlib.import_module("tasks")

    for module_info in pkgutil.iter_modules(tasks_package.__path__):
        if module_info.name == "tests":
            continue
        importlib.import_module(f"tasks.{module_info.name}")


_import_all_task_modules()

app.conf.beat_schedule = {
    "heartbeat-every-minute": {
        "task": "tasks.demo.heartbeat",
        "schedule": 60.0,
    },
}
