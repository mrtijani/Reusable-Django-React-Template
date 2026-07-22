"""Tasks are thin. These tests confirm they are registered and return correctly;
they deliberately do not test business logic, because tasks must not contain any."""

from config.celery import app
from tasks.demo import echo, heartbeat


def test_celery_app_is_configured_with_the_project_broker() -> None:
    from django.conf import settings

    assert app.conf.broker_url == settings.CELERY_BROKER_URL


def test_echo_task_is_registered() -> None:
    assert "tasks.demo.echo" in app.tasks


def test_heartbeat_task_is_registered() -> None:
    assert "tasks.demo.heartbeat" in app.tasks


def test_echo_returns_its_message() -> None:
    # CELERY_TASK_ALWAYS_EAGER is set in config/settings/test.py, so this runs inline.
    result = echo.delay("hello")
    assert result.get(timeout=5) == "echo: hello"


def test_heartbeat_returns_an_ok_marker() -> None:
    result = heartbeat.delay()
    assert result.get(timeout=5) == "heartbeat ok"


def test_beat_schedule_contains_the_heartbeat() -> None:
    assert "heartbeat-every-minute" in app.conf.beat_schedule
    entry = app.conf.beat_schedule["heartbeat-every-minute"]
    assert entry["task"] == "tasks.demo.heartbeat"
    assert entry["schedule"] == 60.0
