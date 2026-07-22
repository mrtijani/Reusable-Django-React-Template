"""Probes are thin adapters. We test that they report correctly, using the real
database (pytest-django provides it) and fakes for the network services."""

from unittest import mock

import pytest

from integrations import probes


@pytest.mark.django_db
def test_probe_database_returns_true_against_a_live_database() -> None:
    assert probes.probe_database() is True


def test_probe_redis_returns_true_when_ping_succeeds() -> None:
    fake_client = mock.Mock()
    fake_client.ping.return_value = True
    with mock.patch.object(probes, "_redis_client", return_value=fake_client):
        assert probes.probe_redis() is True


def test_probe_redis_returns_false_when_ping_fails() -> None:
    fake_client = mock.Mock()
    fake_client.ping.side_effect = ConnectionError("down")
    with mock.patch.object(probes, "_redis_client", return_value=fake_client):
        assert probes.probe_redis() is False


def test_probe_celery_returns_true_when_a_worker_replies() -> None:
    fake_control = mock.Mock()
    fake_control.ping.return_value = [{"celery@worker": {"ok": "pong"}}]
    with mock.patch.object(probes, "_celery_control", return_value=fake_control):
        assert probes.probe_celery() is True


def test_probe_celery_returns_false_when_no_worker_replies() -> None:
    fake_control = mock.Mock()
    fake_control.ping.return_value = []
    with mock.patch.object(probes, "_celery_control", return_value=fake_control):
        assert probes.probe_celery() is False
