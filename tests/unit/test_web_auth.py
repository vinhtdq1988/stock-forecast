"""Xác thực của dashboard (FR-015): băm mật khẩu, khóa API, token phiên, giới hạn đăng nhập sai."""

import base64
import json
from datetime import UTC, datetime, timedelta

import pytest

from stock_analysis.web.auth import (
    LoginLimiter,
    create_session,
    hash_password,
    new_api_key,
    verify_api_key,
    verify_password,
    verify_session,
)

NOW = datetime(2024, 6, 28, 22, 0, tzinfo=UTC)
SECRET = "khoa-ky-thu-nghiem-0123456789abcdef"


# --- mật khẩu và khóa API ---------------------------------------------------------------------


def test_a_password_is_verified_against_its_hash() -> None:
    stored = hash_password("mat-khau-dung")

    assert verify_password("mat-khau-dung", stored)
    assert not verify_password("mat-khau-sai", stored)
    assert not verify_password("", stored)


def test_the_hash_is_scrypt_with_a_random_salt_and_never_holds_the_password() -> None:
    first, second = hash_password("mat-khau"), hash_password("mat-khau")

    assert first != second  # muối ngẫu nhiên
    assert first.startswith("scrypt$")
    assert "mat-khau" not in first
    assert verify_password("mat-khau", first)
    assert verify_password("mat-khau", second)


def test_unicode_passwords_work() -> None:
    stored = hash_password("mật-khẩu-có-dấu-🔒")

    assert verify_password("mật-khẩu-có-dấu-🔒", stored)
    assert not verify_password("mat-khau-co-dau", stored)


@pytest.mark.parametrize(
    "broken",
    [
        "",
        "plain-text",
        "scrypt$",
        "scrypt$16384$8$1$not-base64$also-not",
        "scrypt$x$y$z$AAAA$AAAA",
        "md5$16384$8$1$AAAA$AAAA",
        "scrypt$16384$8$1$AAAA",
        "scrypt$99999999999$8$1$AAAA$AAAA",
    ],
)
def test_a_malformed_hash_is_refused_instead_of_raising(broken: str) -> None:
    assert verify_password("bất-kỳ", broken) is False
    assert verify_api_key("bất-kỳ", broken) is False


def test_an_api_key_is_checked_against_its_hash() -> None:
    key = new_api_key()
    stored = hash_password(key)

    assert verify_api_key(key, stored)
    assert not verify_api_key(key + "x", stored)
    assert key not in stored


def test_new_api_keys_are_long_and_different() -> None:
    first, second = new_api_key(), new_api_key()

    assert first != second
    assert len(first) >= 40


# --- token phiên ------------------------------------------------------------------------------


def test_a_session_token_gives_back_its_user() -> None:
    token = create_session("owner", SECRET, now=NOW, hours=12)

    assert verify_session(token, SECRET, now=NOW + timedelta(hours=11)) == "owner"


def test_the_token_holds_only_the_user_name_and_the_expiry() -> None:
    token = create_session("owner", SECRET, now=NOW, hours=12)

    payload, _, signature = token.partition(".")
    padded = payload + "=" * (-len(payload) % 4)
    claims = json.loads(base64.urlsafe_b64decode(padded))

    assert set(claims) == {"user", "exp"}
    assert claims["user"] == "owner"
    assert claims["exp"] == int((NOW + timedelta(hours=12)).timestamp())
    assert signature


def test_an_expired_token_is_refused() -> None:
    token = create_session("owner", SECRET, now=NOW, hours=12)

    assert verify_session(token, SECRET, now=NOW + timedelta(hours=12, seconds=1)) is None


def test_a_token_signed_with_another_key_is_refused() -> None:
    token = create_session("owner", SECRET, now=NOW, hours=12)

    assert verify_session(token, SECRET + "x", now=NOW) is None


def test_a_token_whose_content_was_changed_is_refused() -> None:
    token = create_session("owner", SECRET, now=NOW, hours=12)
    payload, _, signature = token.partition(".")
    forged_claims = {"user": "admin", "exp": int((NOW + timedelta(days=365)).timestamp())}
    forged = base64.urlsafe_b64encode(json.dumps(forged_claims).encode()).decode().rstrip("=")

    assert verify_session(f"{forged}.{signature}", SECRET, now=NOW) is None
    assert verify_session(f"{payload}.{signature[:-2]}AA", SECRET, now=NOW) is None


@pytest.mark.parametrize("junk", ["", ".", "abc", "a.b.c", "!!!.???", "e30.e30"])
def test_a_malformed_token_is_refused(junk: str) -> None:
    assert verify_session(junk, SECRET, now=NOW) is None


def test_an_empty_signing_key_is_never_accepted() -> None:
    with pytest.raises(ValueError, match="khóa ký"):
        create_session("owner", "", now=NOW, hours=12)
    assert verify_session("a.b", "", now=NOW) is None


# --- giới hạn đăng nhập sai -------------------------------------------------------------------


class Clock:
    def __init__(self) -> None:
        self.current = NOW

    def __call__(self) -> datetime:
        return self.current

    def advance(self, **delta: float) -> None:
        self.current += timedelta(**delta)


def limiter(clock: Clock) -> LoginLimiter:
    return LoginLimiter(max_attempts=3, window=timedelta(minutes=10), now=clock)


def test_the_attempts_up_to_the_limit_are_allowed() -> None:
    clock = Clock()
    guard = limiter(clock)

    for _ in range(3):
        assert not guard.blocked("1.2.3.4")
        guard.record_failure("1.2.3.4")

    assert guard.blocked("1.2.3.4")


def test_the_block_ends_when_the_window_passes() -> None:
    clock = Clock()
    guard = limiter(clock)
    for _ in range(3):
        guard.record_failure("1.2.3.4")
    assert guard.blocked("1.2.3.4")

    clock.advance(minutes=9, seconds=59)
    assert guard.blocked("1.2.3.4")
    clock.advance(seconds=2)

    assert not guard.blocked("1.2.3.4")


def test_failures_are_counted_per_client() -> None:
    guard = limiter(Clock())
    for _ in range(3):
        guard.record_failure("1.2.3.4")

    assert guard.blocked("1.2.3.4")
    assert not guard.blocked("5.6.7.8")


def test_a_correct_login_is_not_counted_and_clears_the_failures() -> None:
    guard = limiter(Clock())
    guard.record_failure("1.2.3.4")
    guard.record_failure("1.2.3.4")

    guard.record_success("1.2.3.4")
    for _ in range(2):
        guard.record_failure("1.2.3.4")

    assert not guard.blocked("1.2.3.4")


def test_old_failures_slide_out_of_the_window() -> None:
    clock = Clock()
    guard = limiter(clock)
    guard.record_failure("1.2.3.4")
    guard.record_failure("1.2.3.4")
    clock.advance(minutes=11)
    guard.record_failure("1.2.3.4")

    assert not guard.blocked("1.2.3.4")


def test_the_memory_of_the_limiter_does_not_grow_without_bound() -> None:
    clock = Clock()
    guard = limiter(clock)
    for client in range(500):
        guard.record_failure(f"10.0.{client // 250}.{client % 250}")
    clock.advance(minutes=11)

    guard.record_failure("9.9.9.9")

    assert guard.tracked_clients() == 1
