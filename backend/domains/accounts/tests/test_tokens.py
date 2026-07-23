"""Token issuance and consumption.

Time is injected rather than read from the clock, so expiry is tested by moving
the clock forward instead of sleeping.
"""

import datetime as dt

import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext

from domains.accounts import tokens
from domains.accounts.errors import InvalidToken
from domains.accounts.models import EmailVerificationToken, User

pytestmark = pytest.mark.django_db

LIFETIME = dt.timedelta(hours=24)
T0 = dt.datetime(2026, 1, 1, 12, 0, tzinfo=dt.UTC)


@pytest.fixture
def user() -> User:
    return User.objects.create_user(email="a@example.com", password="pw-12345")


def test_issued_token_is_not_stored_in_plaintext(user: User) -> None:
    row, raw = tokens.issue(EmailVerificationToken, user=user, lifetime=LIFETIME, now=T0)
    assert row.token_hash != raw
    assert raw not in row.token_hash
    assert len(raw) >= 32, "the token needs enough entropy to resist guessing"


def test_valid_token_is_consumable(user: User) -> None:
    _, raw = tokens.issue(EmailVerificationToken, user=user, lifetime=LIFETIME, now=T0)
    consumed = tokens.consume(EmailVerificationToken, raw_token=raw, now=T0)
    assert consumed.user == user


def test_token_is_single_use(user: User) -> None:
    _, raw = tokens.issue(EmailVerificationToken, user=user, lifetime=LIFETIME, now=T0)
    tokens.consume(EmailVerificationToken, raw_token=raw, now=T0)
    with pytest.raises(InvalidToken):
        tokens.consume(EmailVerificationToken, raw_token=raw, now=T0)


def test_expired_token_is_rejected(user: User) -> None:
    _, raw = tokens.issue(EmailVerificationToken, user=user, lifetime=LIFETIME, now=T0)
    expired_at = T0 + LIFETIME + dt.timedelta(seconds=1)
    with pytest.raises(InvalidToken):
        tokens.consume(EmailVerificationToken, raw_token=raw, now=expired_at)


def test_unknown_token_is_rejected() -> None:
    with pytest.raises(InvalidToken):
        tokens.consume(EmailVerificationToken, raw_token="not-a-real-token", now=T0)


def test_consume_locks_the_row_for_update(user: User) -> None:
    """consume() must guard its read-check-write with SELECT ... FOR UPDATE.

    Without the lock, two concurrent callers presenting the same raw token
    could both pass the used_at check before either writes it, consuming a
    single-use token twice. This asserts the real, checkable property that
    the fix relies on: the lookup query issued by consume() is a locking
    read. A true concurrency race isn't reproducible with Django's
    single-threaded test client, so this is the closest verifiable proxy.
    """
    _, raw = tokens.issue(EmailVerificationToken, user=user, lifetime=LIFETIME, now=T0)

    with CaptureQueriesContext(connection) as ctx:
        tokens.consume(EmailVerificationToken, raw_token=raw, now=T0)

    lookup_queries = [q["sql"] for q in ctx.captured_queries if "token_hash" in q["sql"]]
    assert lookup_queries, "expected consume() to query on token_hash"
    assert any("FOR UPDATE" in sql.upper() for sql in lookup_queries), (
        "consume() must select the token row FOR UPDATE to make the "
        "read-check-write atomic under concurrency"
    )
