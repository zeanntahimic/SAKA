"""OTP and Verification Service (Lab 12 Infrastructure Services, Figure 38).

Who makes and texts the 6-digit code (team decision 8 Dec 2026, docs/changes-from-labs.md C31):
  * Numbers on Supabase's test list (Authentication > Phone > Test phone numbers): Supabase accepts
    their fixed code and texts nothing, so no load is used.
  * Every other number: Supabase has no SMS company set up (its Twilio setting is only a filler), so
    SAKA makes the code itself, keeps it (hashed) in users.otp_code / users.otp_expires_at for
    5 minutes, and texts it through SMSGate (services/sms.py, purpose "login code"). When the code
    is right, the backend marks the number verified in Supabase Auth and logs the person in.
SAKA's own rules for both:
  * 5 wrong tries lock codes for 15 minutes (counted in users.wrong_otp_tries / users.locked_until)
  * 60 seconds between codes
The same rules (CLAUDE.md: "Same limits for every OTP and verification code") are used by the codes
that only check a number, without logging in: a new account number (Settings > Account, UC13) and
another number for SMS alerts (UC10). text_code() texts those; the caller keeps the hash.
"""

import hashlib
import logging
import re
import secrets
from datetime import datetime, timedelta, timezone

from supabase import ClientOptions, create_client
from supabase_auth.errors import AuthApiError

import config
from data import users
from data.supabase_client import get_client

log = logging.getLogger("saka.otp")

# Fixed rules from the labs (CLAUDE.md section 5).
MAX_WRONG_TRIES = 5
LOCK_TIME = timedelta(minutes=15)
RESEND_WAIT_SECONDS = 60
CODE_LIFETIME = timedelta(minutes=5)  # SAKA's own codes (Supabase's test codes follow Supabase)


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


def make_code() -> str:
    """A random 6-digit code, e.g. "048213"."""
    return f"{secrets.randbelow(1_000_000):06d}"


def code_hash(phone: str, code: str) -> str:
    """What is saved in users.otp_code: never the code itself."""
    return hashlib.sha256(f"{phone}:{code}".encode()).hexdigest()


def resend_wait_left(otp_expires_at: datetime | None, now: datetime) -> int:
    """Seconds still to wait before a new SAKA code may be sent (0 = may send now)."""
    if otp_expires_at is None:
        return 0
    sent_at = otp_expires_at - CODE_LIFETIME
    left = RESEND_WAIT_SECONDS - (now - sent_at).total_seconds()
    return max(0, int(left + 0.999))


def is_right_code(saved_hash: str | None, otp_expires_at: datetime | None, phone: str, code: str, now: datetime) -> bool:
    """Right = same code as the one texted, and its 5 minutes are not over."""
    if not saved_hash or otp_expires_at is None or now >= otp_expires_at:
        return False
    return secrets.compare_digest(saved_hash, code_hash(phone, code.strip()))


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


SMS_COULD_NOT_SEND = "We couldn't send the code. Please try again."


def send_code(phone: str) -> None:
    """Get a code to the number: a Supabase test number needs nothing; any other number gets
    SAKA's own code by SMS (SMSGate)."""
    try:
        _one_time_auth_client().sign_in_with_otp({"phone": phone, "options": {"should_create_user": False}})
    except AuthApiError as error:
        if error.code == "over_sms_send_rate_limit":
            raise OtpError("resend_too_soon", 429, "Please wait before asking for a new code.")
        if error.code != "sms_send_failed":
            raise OtpError("sms_failed", 502, f"We couldn't send the code. ({error.code}: {error.message})")
        # Supabase could not text it (no SMS company): SAKA texts its own code.
        send_own_code(phone)
        return
    # A Supabase test number: its fixed code is used, so forget any older SAKA code.
    user = users.find_by_phone(phone)
    if user and user.get("otp_code"):
        users.update(user["user_id"], {"otp_code": None, "otp_expires_at": None})


def send_own_code(phone: str) -> None:
    """Make a code, text it through SMSGate, and keep its hash for 5 minutes."""
    user = users.find_by_phone(phone)
    if user is None:
        raise OtpError("no_account", 404, "This number has no account. Please sign up.")
    current = now()
    if user.get("otp_code") and resend_wait_left(parse_time(user.get("otp_expires_at")), current) > 0:
        raise OtpError("resend_too_soon", 429, "Please wait before asking for a new code.")
    code = text_code(phone, user.get("language"), user["user_id"])
    users.update(user["user_id"], {"otp_code": code_hash(phone, code),
                                   "otp_expires_at": (current + CODE_LIFETIME).isoformat()})


def text_code(phone: str, language: str | None, user_id: str | None) -> str:
    """Make a 6-digit code and text it to the number through SMSGate. Returns the code (the caller
    keeps only its hash). Needs SMS_MODE cloud or local: in mock mode nothing could reach the phone."""
    from services import sms, sms_texts  # here, because services/sms.py imports this file

    if sms.settings().mode == sms.MOCK:
        log.warning("Code for %s not sent: SMS_MODE=mock. Use cloud or local.", sms.mask(phone))
        raise OtpError("sms_failed", 502, SMS_COULD_NOT_SEND)
    code = make_code()
    row = sms.send_sms(phone, sms_texts.text(language, "loginCode", code=code), sms.LOGIN_CODE,
                       user_id=user_id, language=language)
    if row.get("status") == sms.FAILED:
        raise OtpError("sms_failed", 502, SMS_COULD_NOT_SEND)
    return code


def check_code(phone: str, code: str) -> dict | None:
    """Return the login tokens if the code is right, or None if it is wrong or expired."""
    user = users.find_by_phone(phone)
    if user and user.get("otp_code"):
        return check_own_code(user, phone, code)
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


def check_own_code(user: dict, phone: str, code: str) -> dict | None:
    """SAKA's own code: if right, mark the number verified in Supabase Auth and log the person in.
    The login itself uses a long random password made for this one log in and never kept."""
    if not is_right_code(user.get("otp_code"), parse_time(user.get("otp_expires_at")), phone, code, now()):
        return None
    users.update(user["user_id"], {"otp_code": None, "otp_expires_at": None})  # a code works once
    one_time_password = secrets.token_urlsafe(32)
    get_client().auth.admin.update_user_by_id(user["user_id"], {"phone_confirm": True, "password": one_time_password})
    session = _one_time_auth_client().sign_in_with_password({"phone": phone, "password": one_time_password}).session
    return {"access_token": session.access_token, "refresh_token": session.refresh_token}


def now() -> datetime:
    return datetime.now(timezone.utc)
