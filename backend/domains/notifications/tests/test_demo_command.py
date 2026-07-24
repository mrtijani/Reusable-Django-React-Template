from __future__ import annotations

import pytest
from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import override_settings
from pytest_django.fixtures import DjangoCaptureOnCommitCallbacks

from domains.accounts.models import User
from domains.notifications import catalogue
from domains.notifications.models import Notification

pytestmark = pytest.mark.django_db


@override_settings(DEBUG=True)
def test_it_creates_an_in_app_notification(
    django_capture_on_commit_callbacks: DjangoCaptureOnCommitCallbacks, owner: User
) -> None:
    with django_capture_on_commit_callbacks(execute=True):
        call_command("emit_demo_notification", owner.email, "--title", "Hello")

    notification = Notification.objects.get(recipient=owner)
    assert notification.title == "Hello"
    assert notification.event_type == catalogue.SYSTEM_ANNOUNCEMENT


@override_settings(DEBUG=True)
def test_an_unknown_address_fails_loudly() -> None:
    with pytest.raises(CommandError):
        call_command("emit_demo_notification", "nobody@example.com")


@override_settings(DEBUG=False)
def test_it_refuses_to_run_outside_debug(owner: User) -> None:
    with pytest.raises(CommandError):
        call_command("emit_demo_notification", owner.email)
