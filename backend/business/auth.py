"""UC1 Authentication, MVP part: farmer sign-up and log in with a phone number and OTP.
(User Account Management Subsystem: Authentication Function, Lab 12 Figure 20.)
Admin sign-up through an invite link: business/admin_accounts.py (UC14); after the right code,
verify-otp finishes it here (finish_invited_sign_up).

Flow:  app -> /auth/sign-up or /auth/request-otp  (code is texted)
       app -> /auth/verify-otp                     (returns login tokens for the app)
Method names follow the Lab 8 User / Farmer classes: signUp(), requestOTP(), verifyOTP().
"""

import logging
from typing import Literal

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from business import admin_accounts
from data import locations, notification_settings, sms_subscriptions, users
from services import otp, sms_texts

log = logging.getLogger("saka.auth")

router = APIRouter(prefix="/auth", tags=["UC1 Authentication"])


def fail(code: str, status: int, message: str, **extra) -> HTTPException:
    """An error the app can show; `code` matches a key in the app's translations."""
    return HTTPException(status_code=status, detail={"code": code, "message": message, **extra})


def valid_phone_or_fail(raw: str) -> str:
    phone = otp.normalize_phone(raw)
    if phone is None:
        raise fail("invalid_phone", 400, "Please enter a valid, registered mobile number")
    return phone


def stop_if_locked(user: dict) -> None:
    locked_until = otp.parse_time(user.get("locked_until"))
    if otp.is_locked(locked_until, otp.now()):
        raise fail("locked", 423, "Too many wrong tries", locked_until=locked_until.isoformat())


def send_or_fail(phone: str) -> dict:
    try:
        otp.send_code(phone)
    except otp.OtpError as error:
        raise fail(error.code, error.status, error.message)
    return {"sent_to": phone, "resend_wait_seconds": otp.RESEND_WAIT_SECONDS}


class SignUpRequest(BaseModel):
    phone_number: str
    psgc_code: str
    sms_alerts: bool = False
    terms_accepted: bool = False
    language: Literal["English", "Cebu-Bisaya"] = "English"


class RequestOtpRequest(BaseModel):
    phone_number: str
    purpose: Literal["login", "signup"] = "login"  # "signup" = resend during an unfinished sign-up


class VerifyOtpRequest(BaseModel):
    phone_number: str
    code: str


@router.post("/sign-up")
def sign_up(body: SignUpRequest):
    """Farmer signs up: save the account details, then text a code to verify the number."""
    phone = valid_phone_or_fail(body.phone_number)
    if not body.terms_accepted:
        raise fail("terms_required", 400, "Please accept the Terms of Service and Privacy Policy.")
    if not locations.exists(body.psgc_code):
        raise fail("location_required", 400, "Please choose your farm location.")

    user = users.find_by_phone(phone)
    if user and otp.is_phone_verified(user["user_id"]):
        raise fail("has_account", 409, "This number already has an account. Please log in.")

    if user:  # an unfinished sign-up: keep the account, update its details
        stop_if_locked(user)
        user_id = user["user_id"]
        users.update(user_id, {"psgc_code": body.psgc_code, "language": body.language, "terms_accepted": True})
    else:
        user_id = otp.ensure_auth_user(phone)
        users.create_farmer(user_id, phone, body.psgc_code, body.language)

    notification_settings.create_defaults(user_id)
    sms_subscriptions.replace_pending(
        user_id,
        phone if body.sms_alerts else None,
        language=sms_texts.language_code(body.language),
        psgc_code=body.psgc_code,
    )
    return send_or_fail(phone)


@router.post("/request-otp")
def request_otp(body: RequestOtpRequest):
    """Log in (or resend a sign-up code): text a new code to a known number."""
    phone = valid_phone_or_fail(body.phone_number)
    user = users.find_by_phone(phone)
    verified = bool(user) and otp.is_phone_verified(user["user_id"])
    if body.purpose == "login" and not verified:
        raise fail("no_account", 404, "This number has no account. Please sign up.")
    if body.purpose == "signup" and (not user or verified):
        raise fail("no_account", 404, "This number has no account. Please sign up.")
    stop_if_locked(user)
    return send_or_fail(phone)


@router.post("/verify-otp")
def verify_otp(body: VerifyOtpRequest):
    """Check the code. Right: log in. Wrong: count it, and lock after 5 wrong tries."""
    phone = valid_phone_or_fail(body.phone_number)
    user = users.find_by_phone(phone)
    if user is None:
        raise fail("no_account", 404, "This number has no account. Please sign up.")
    stop_if_locked(user)

    tokens = otp.check_code(phone, body.code.strip())
    if tokens is None:
        tries, locked_until = otp.after_wrong_try(user.get("wrong_otp_tries") or 0, otp.now())
        users.update(
            user["user_id"],
            {"wrong_otp_tries": tries, "locked_until": locked_until.isoformat() if locked_until else None},
        )
        if locked_until:
            raise fail("locked", 423, "Too many wrong tries", locked_until=locked_until.isoformat())
        raise fail("wrong_code", 400, "Wrong or expired code.", tries_left=otp.MAX_WRONG_TRIES - tries)

    users.update(user["user_id"], {"wrong_otp_tries": 0, "locked_until": None})
    admin_accounts.finish_invited_sign_up(user)  # came through an admin invite link: now a Pending admin
    try:
        sms_subscriptions.activate_pending(user["user_id"])  # "Send me SMS alerts" from sign-up
    except Exception:  # noqa: BLE001  (an SMS problem must never stop a log in)
        log.exception("Could not turn on the sign-up SMS subscription of %s", user["user_id"])
    return tokens
