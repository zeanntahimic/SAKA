"""Tests for the OTP rules: phone format and the 5-tries / 15-minute lock."""

from datetime import datetime, timedelta, timezone

import pytest

from services.otp import LOCK_TIME, after_wrong_try, is_locked, normalize_phone

NOW = datetime(2026, 12, 5, 9, 0, tzinfo=timezone.utc)


@pytest.mark.parametrize(
    "typed",
    ["09171234567", "9171234567", "639171234567", "+639171234567", "+63 917 123 4567", "0917-123-4567"],
)
def test_ph_mobile_numbers_are_accepted(typed):
    assert normalize_phone(typed) == "+639171234567"


@pytest.mark.parametrize("typed", ["", "12345", "0817123456", "+6391712345678", "+1 917 123 4567", "abc"])
def test_other_numbers_are_refused(typed):
    assert normalize_phone(typed) is None


def test_first_four_wrong_tries_only_count():
    tries = 0
    for expected in range(1, 5):
        tries, locked_until = after_wrong_try(tries, NOW)
        assert tries == expected
        assert locked_until is None


def test_fifth_wrong_try_locks_for_15_minutes():
    tries, locked_until = after_wrong_try(4, NOW)
    assert tries == 0
    assert locked_until == NOW + timedelta(minutes=15) == NOW + LOCK_TIME


def test_lock_ends_after_15_minutes():
    locked_until = NOW + LOCK_TIME
    assert is_locked(locked_until, NOW + timedelta(minutes=14, seconds=59))
    assert not is_locked(locked_until, NOW + timedelta(minutes=15))
    assert not is_locked(None, NOW)
