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
    task = mock.MagicMock()
    with mock.patch.dict(celery_app.tasks, {_SEND_EMAIL_TASK_NAME: task}):
        QueuedEmailSender().send(to="a@example.com", subject="Hi", body="the body")

    task.delay.assert_called_once_with(to="a@example.com", subject="Hi", body="the body", html=None)


@override_settings(EMAIL_BACKEND_ADAPTER="console")
def test_queued_sender_runs_inline_under_task_always_eager() -> None:
    """The adapter must respect CELERY_TASK_ALWAYS_EAGER, not bypass it.

    `current_app.send_task` — which this adapter used to call — deliberately
    ignores task_always_eager (celery/app/base.py, AlwaysEagerIgnored), so it
    publishes to the real broker even under the test settings. That makes the
    suite silently depend on a live Redis. Resolving the task from the registry
    and calling `.delay()` goes through apply_async, which honours the setting.
    This test proves it by asserting the CONSOLE ADAPTER ACTUALLY RAN in-process
    during the send: if the message had been published to a broker instead,
    nothing would have been logged here.
    """
    assert celery_app.conf.task_always_eager is True, "test settings must enable eager mode"

    with mock.patch("integrations.email.console.ConsoleEmailSender.send") as delivered:
        QueuedEmailSender().send(to="a@example.com", subject="Hi", body="the body")

    delivered.assert_called_once_with(to="a@example.com", subject="Hi", body="the body", html=None)


def test_the_task_name_the_queued_sender_dispatches_by_is_actually_registered() -> None:
    # QueuedEmailSender dispatches by name string rather than importing the
    # task (see its module docstring for why). That trades away the
    # import-time guarantee that the task exists, so this test restores an
    # equivalent guarantee at test time: the name must resolve in Celery's own
    # live task registry, not merely match a literal duplicated in this file.
    assert _SEND_EMAIL_TASK_NAME in celery_app.tasks


@override_settings(DEFAULT_FROM_EMAIL="no-reply@example.com")
def test_smtp_sender_attaches_an_html_alternative_when_given_one() -> None:
    """A templated notification email is multipart: text for clients that want
    it, HTML for the rest. Without the alternative the HTML is simply lost."""
    with mock.patch("integrations.email.smtp.EmailMultiAlternatives") as message_class:
        SmtpEmailSender().send(
            to="a@example.com", subject="Hi", body="plain text", html="<p>rich</p>"
        )

    message_class.assert_called_once_with(
        subject="Hi",
        body="plain text",
        from_email="no-reply@example.com",
        to=["a@example.com"],
    )
    message = message_class.return_value
    message.attach_alternative.assert_called_once_with("<p>rich</p>", "text/html")
    message.send.assert_called_once_with(fail_silently=False)


@override_settings(DEFAULT_FROM_EMAIL="no-reply@example.com")
def test_smtp_sender_still_uses_plain_send_mail_without_html() -> None:
    """The existing identity emails pass no html and must not change behaviour."""
    with mock.patch("integrations.email.smtp.send_mail") as send_mail:
        SmtpEmailSender().send(to="a@example.com", subject="Hi", body="the body")

    send_mail.assert_called_once_with(
        subject="Hi",
        message="the body",
        from_email="no-reply@example.com",
        recipient_list=["a@example.com"],
        fail_silently=False,
    )


def test_console_sender_notes_the_html_part(caplog: pytest.LogCaptureFixture) -> None:
    with caplog.at_level(logging.INFO, logger="integrations.email.console"):
        ConsoleEmailSender().send(
            to="a@example.com", subject="Hi", body="plain", html="<p>rich</p>"
        )
    assert "html" in caplog.text.lower()


def test_queued_sender_threads_html_through_to_the_task() -> None:
    task = mock.MagicMock()
    with mock.patch.dict(celery_app.tasks, {_SEND_EMAIL_TASK_NAME: task}):
        QueuedEmailSender().send(to="a@example.com", subject="Hi", body="plain", html="<p>rich</p>")

    task.delay.assert_called_once_with(
        to="a@example.com", subject="Hi", body="plain", html="<p>rich</p>"
    )
