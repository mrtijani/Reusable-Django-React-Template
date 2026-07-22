"""Celery application.

Task modules live in tasks/ and must stay thin — they orchestrate by calling
into domains/, exactly as API views do. Business logic in a task body is the
same violation as business logic in a view.
"""

import os

from celery import Celery

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings.dev")

app = Celery("app")

# All Celery settings are read from Django settings under the CELERY_ prefix.
app.config_from_object("django.conf:settings", namespace="CELERY")

app.autodiscover_tasks(["tasks"], related_name="demo")

app.conf.beat_schedule = {
    "heartbeat-every-minute": {
        "task": "tasks.demo.heartbeat",
        "schedule": 60.0,
    },
}
