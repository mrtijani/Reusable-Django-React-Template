"""Email adapters are thin. They deliver a message and make no decisions.

The factory is tested because "which adapter is live" is configuration, and
configuration that is never asserted is configuration that silently drifts.
"""

from __future__ import annotations

import logging
from unittest import mock

import pytest
from django.core.exceptions import ImproperlyConfigured
from django.test import override_settings

from config.celery import app as celery_app
from integrations.email import get_email_sender
from integrations.email.console import ConsoleEmailSender
from integrations.email.queued import _SEND_EMAIL_TASK_NAME, QueuedEmailSender
from integrations.email.smtp import SmtpEmailSender


def test_console_sender_writes_the_whole_message_to_the_log(
    caplog: pytest.LogCaptureFixture,
) -> None:
    with caplog.at_level(logging.INFO, logger="integrations.email.console"):
        ConsoleEmailSender().send(to="a@example.com", subject="Hi", body="the body")

    logged = caplog.text
    assert "a@example.com" in logged
    assert "Hi" in logged
    assert "the body" in logged, "a developer must be able to click the link from the log"


@override_settings(EMAIL_BACKEND_ADAPTER="console")
def test_the_default_adapter_is_the_console_one() -> None:
    assert isinstance(get_email_sender(), ConsoleEmailSender)


@override_settings(EMAIL_BACKEND_ADAPTER="smtp")
def test_the_smtp_adapter_is_selectable_by_configuration() -> None:
    assert isinstance(get_email_sender(), SmtpEmailSender)


@override_settings(EMAIL_BACKEND_ADAPTER="carrier-pigeon")
def test_an_unknown_adapter_fails_loudly() -> None:
    with pytest.raises(ImproperlyConfigured) as exc:
        get_email_sender()
    assert "carrier-pigeon" in str(exc.value)


@override_settings(DEFAULT_FROM_EMAIL="no-reply@example.com")
def test_smtp_sender_delegates_to_djangos_mail_backend() -> None:
    with mock.patch("integrations.email.smtp.send_mail") as send_mail:
        SmtpEmailSender().send(to="a@example.com", subject="Hi", body="the body")

    send_mail.assert_called_once_with(
        subject="Hi",
        message="the body",
        from_email="no-reply@example.com",
        recipient_list=["a@example.com"],
        fail_silently=False,
    )


def test_queued_sender_enqueues_instead_of_delivering() -> None:
    with mock.patch("integrations.email.queued.current_app") as current_app:
        QueuedEmailSender().send(to="a@example.com", subject="Hi", body="the body")

    current_app.send_task.assert_called_once_with(
        _SEND_EMAIL_TASK_NAME,
        kwargs={"to": "a@example.com", "subject": "Hi", "body": "the body"},
    )


def test_the_task_name_the_queued_sender_dispatches_by_is_actually_registered() -> None:
    # QueuedEmailSender dispatches by name string rather than importing the
    # task (see its module docstring for why). That trades away the
    # import-time guarantee that the task exists, so this test restores an
    # equivalent guarantee at test time: the name must resolve in Celery's own
    # live task registry, not merely match a literal duplicated in this file.
    assert _SEND_EMAIL_TASK_NAME in celery_app.tasks
