"""The send task is a wrapper. It resolves the adapter, delegates, and — when
delivery fails — logs and re-raises so Celery records the failure. A task that
swallows its exception is a task nobody can alert on."""

from __future__ import annotations

import logging
from unittest import mock

import pytest
from celery.exceptions import Retry

from config.celery import app
from tasks.email import send_email_task


def test_the_task_is_registered() -> None:
    assert "tasks.email.send_email" in app.tasks


def test_the_task_delegates_to_the_configured_adapter() -> None:
    sender = mock.Mock()
    with mock.patch("tasks.email.get_email_sender", return_value=sender):
        send_email_task.apply(
            kwargs={"to": "a@example.com", "subject": "Hi", "body": "the body"}
        ).get()

    sender.send.assert_called_once_with(
        to="a@example.com", subject="Hi", body="the body", html=None
    )


def test_a_delivery_failure_is_logged_and_re_raised(caplog: pytest.LogCaptureFixture) -> None:
    sender = mock.Mock()
    sender.send.side_effect = RuntimeError("mail server refused the connection")

    with (
        mock.patch("tasks.email.get_email_sender", return_value=sender),
        caplog.at_level(logging.ERROR, logger="tasks.email"),
        pytest.raises(Retry) as exc_info,
    ):
        # .apply() runs inline and, unlike .delay(), re-raises rather than
        # returning a failed AsyncResult, so the propagation is assertable.
        #
        # autoretry_for wraps the task body: our own `raise` is caught by
        # celery's autoretry wrapper, which calls self.retry(exc=exc). In
        # eager execution (as here) that raises celery.exceptions.Retry
        # wrapping the original exception rather than the original
        # exception itself — that is celery 5.6's documented eager-retry
        # behaviour, not a swallowed failure: the original exception is
        # still reachable via Retry.exc, and it is still what surfaced.
        send_email_task.apply(
            kwargs={"to": "a@example.com", "subject": "Hi", "body": "x"},
            throw=True,
        ).get()

    assert isinstance(exc_info.value.exc, RuntimeError)
    assert "a@example.com" in caplog.text
    assert "mail server refused the connection" in caplog.text


def test_the_task_retries_with_backoff() -> None:
    """Transient SMTP failures are the normal case, so the task must retry."""
    # celery-types has no stub for the attributes add_autoretry_behaviour()
    # attaches to the task instance at decoration time; type: ignore is honest
    # about that gap rather than fabricating a static type for it.
    assert send_email_task.autoretry_for == (Exception,)  # type: ignore[attr-defined]
    assert send_email_task.retry_backoff is True  # type: ignore[attr-defined]
    assert send_email_task.max_retries == 5
