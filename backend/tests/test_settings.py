"""The production settings module must refuse to import without real secrets."""

import importlib
import os
from types import ModuleType
from unittest import mock

import pytest


def _reimport_prod() -> ModuleType:
    import config.settings.prod as prod_module

    return importlib.reload(prod_module)


def test_prod_settings_raise_when_secret_key_missing() -> None:
    # config/settings/prod.py's MissingSecretError is defined *inside* the module
    # under test and re-executed by importlib.reload() on every call, so a
    # `from config.settings.prod import MissingSecretError` captured before the
    # reload would bind a class object from the *previous* execution — a
    # different identity than the one the reloaded module actually raises, so
    # pytest.raises(MissingSecretError) would spuriously fail. RuntimeError is
    # MissingSecretError's stable, non-reloaded base class: still specific
    # enough that this fails if `_require_secrets()` stopped raising entirely,
    # without being fooled by an unrelated error the way bare `Exception` would.
    env = {k: v for k, v in os.environ.items() if k != "DJANGO_SECRET_KEY"}
    env["POSTGRES_PASSWORD"] = "a-real-password"
    with mock.patch.dict(os.environ, env, clear=True):
        with pytest.raises(RuntimeError) as excinfo:
            _reimport_prod()
        assert "DJANGO_SECRET_KEY" in str(excinfo.value)


def test_prod_settings_raise_when_secret_key_is_the_development_default() -> None:
    env = {
        "DJANGO_SECRET_KEY": "insecure-local-development-key-do-not-use-in-production",
        "POSTGRES_PASSWORD": "a-real-password",
    }
    with mock.patch.dict(os.environ, env, clear=True):
        with pytest.raises(RuntimeError) as excinfo:
            _reimport_prod()
        assert "DJANGO_SECRET_KEY" in str(excinfo.value)


def test_prod_settings_import_cleanly_with_real_secrets() -> None:
    env = {
        "DJANGO_SECRET_KEY": "a-genuinely-random-production-value",
        "POSTGRES_PASSWORD": "a-real-password",
        "PAYSTACK_SECRET_KEY": "sk_live_a-real-paystack-secret",
    }
    with mock.patch.dict(os.environ, env, clear=True):
        prod = _reimport_prod()
        assert prod.DEBUG is False
        assert prod.SESSION_COOKIE_SECURE is True
