"""OTP and Verification Service (Lab 12 Infrastructure Services, Figure 38).

Supabase Auth makes the 6-digit code, texts it, and checks it. This service adds SAKA's own rules:
  * 5 wrong tries lock codes for 15 minutes (counted in users.wrong_otp_tries / users.locked_until)
  * 60 seconds between codes (Supabase's SMS limit; we turn its error into a clear message)
"""

import re
from datetime import datetime, timedelta, timezone

from supabase import ClientOptions, create_client
from supabase_auth.errors import AuthApiError

import config
from data.supabase_client import get_client

# Fixed rules from the labs (CLAUDE.md section 5).
MAX_WRONG_TRIES = 5
LOCK_TIME = timedelta(minutes=15)
RESEND_WAIT_SECONDS = 60


class OtpError(Exception):
    """A problem the app should show to the user. `code` is a key in the app's translations."""

    def __init__(self, code: str, status: int, message: str):
        super().__init__(message)
        self.code = code
        self.status = status
        self.message = message


# ---------------------------------------------------------------------------
# Rules (no internet needed, so they are easy to test)
# ---------------------------------------------------------------------------


def normalize_phone(raw: str) -> str | None:
    """Turn what the farmer typed into +639XXXXXXXXX, or None if it is not a PH mobile number.
    Accepts 09171234567, 9171234567, 639171234567, +63 917 123 4567."""
    digits = re.sub(r"[\s\-()]", "", raw or "")
    if digits.startswith("+63"):
        rest = digits[3:]
    elif digits.startswith("63") and len(digits) == 12:
        rest = digits[2:]
    elif digits.startswith("0"):
        rest = digits[1:]
    else:
        rest = digits
    return f"+63{rest}" if re.fullmatch(r"9\d{9}", rest) else None


def is_locked(locked_until: datetime | None, now: datetime) -> bool:
    return locked_until is not None and now < locked_until


def after_wrong_try(wrong_tries: int, now: datetime) -> tuple[int, datetime | None]:
    """Count one more wrong code. Returns (new count, locked_until).
    On the 5th wrong try the count starts again and codes are locked for 15 minutes."""
    tries = wrong_tries + 1
    if tries >= MAX_WRONG_TRIES:
        return 0, now + LOCK_TIME
    return tries, None


def parse_time(value: str | None) -> datetime | None:
    return datetime.fromisoformat(value) if value else None


# ---------------------------------------------------------------------------
# Supabase Auth calls
# ---------------------------------------------------------------------------


def _one_time_auth_client():
    """A fresh connection for one code. verify_otp() saves the user's login inside the client
    that calls it, so it must never be the backend's shared (secret key) connection."""
    options = ClientOptions(persist_session=False, auto_refresh_token=False)
    return create_client(config.SUPABASE_URL, config.SUPABASE_PUBLISHABLE_KEY, options).auth


def ensure_auth_user(phone: str) -> str:
    """Return the Supabase Auth user id for this phone, creating the user if needed."""
    admin = get_client().auth.admin
    try:
        return admin.create_user({"phone": phone, "phone_confirm": False}).user.id
    except AuthApiError as error:
        if error.code != "phone_exists":
            raise
    # Already in Supabase Auth (for example an unfinished sign-up): find it.
    # Supabase stores phone numbers without the "+".
    page = 1
    while True:
        users = admin.list_users(page=page, per_page=1000)
        for user in users:
            if user.phone == phone.lstrip("+"):
                return user.id
        if len(users) < 1000:
            raise RuntimeError("Phone exists in Supabase Auth but the user was not found.")
        page += 1


def is_phone_verified(user_id: str) -> bool:
    user = get_client().auth.admin.get_user_by_id(user_id).user
    return user.phone_confirmed_at is not None


def send_code(phone: str) -> None:
    """Ask Supabase to text a 6-digit code (or accept a test number's fixed code)."""
    try:
        _one_time_auth_client().sign_in_with_otp({"phone": phone, "options": {"should_create_user": False}})
    except AuthApiError as error:
        if error.code == "over_sms_send_rate_limit":
            raise OtpError("resend_too_soon", 429, "Please wait before asking for a new code.")
        raise OtpError("sms_failed", 502, f"We couldn't send the code. ({error.code}: {error.message})")


def check_code(phone: str, code: str) -> dict | None:
    """Return the login tokens if the code is right, or None if it is wrong or expired."""
    try:
        response = _one_time_auth_client().verify_otp({"phone": phone, "token": code, "type": "sms"})
    except AuthApiError as error:
        if error.code == "otp_expired":  # Supabase uses this code for wrong *and* expired codes
            return None
        raise
    session = response.session
    if session is None:
        return None
    return {"access_token": session.access_token, "refresh_token": session.refresh_token}


def now() -> datetime:
    return datetime.now(timezone.utc)
