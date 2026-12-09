"""User Account Management Subsystem: Settings Function (UC13, Lucid page 49 and the Lab 12 Settings page).

What the backend does for the Settings screen (simple reads go straight from the app to Supabase;
RLS allows only the user's own rows):
  * PATCH  /settings/location      My Location: province, then city/municipality (from `locations`).
                                   Forecasts, storm and season alerts and Crop Calendar seasons then use it.
  * PATCH  /settings/notifications Push notification types on or off, saved right away (notification_settings).
                                   Admin types only for Active admins.
  * PATCH  /settings/preferences   Language, text size and offline setting saved to the account,
                                   so backend messages can follow the language later.
  * PATCH  /settings/offline/...   Offline Library: "Available offline" for one Saved Crop or My Crops entry,
                                   or "Remove all" (every one turned off; the lists themselves stay).
  * PATCH  /settings/profile       Admins edit their profile; every Master Admin is notified.
  * DELETE /settings/account       Delete account: the login and all the user's records are deleted;
                                   past actions stay only as anonymous totals (usage_events has no user id).
                                   An admin's deletion is reported to every Master Admin.
  * POST   /settings/phone/send-code, /settings/phone/verify
                                   Change phone number (added 9 Dec 2026): a code is texted to the NEW number
                                   (same rules as every code: 60 s between codes, 5 wrong tries lock for
                                   15 minutes). Right code: the login and the account move to the new number.
                                   SMS alerts move too, but only if they went to the old account number
                                   (CLAUDE.md "SMS"); alerts sent to another number (e.g. a parent's) stay.
"""

import logging
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from access import ADMIN, FARMER, CurrentUser, require
from business.auth import fail, stop_if_locked, valid_phone_or_fail
from business.my_crops import own_entry_or_404
from business.notifications import notify
from data import locations, my_crops, notification_settings, saved_crops, sms_subscriptions, users
from data.supabase_client import get_client
from services import otp, sms_texts

log = logging.getLogger("saka.settings")

router = APIRouter(prefix="/settings", tags=["settings"])

LOCATION_CHANGED = "Location updated. Forecasts, alerts, and seasons now use your new location."


def tell_master_admins(message: str) -> None:
    """Master Admin notifications cannot be turned off (CLAUDE.md "Notifications")."""
    for master_id in users.master_admin_ids():
        notify(master_id, notification_type="admin account", setting=None, title="Admin account", message=message)


# --- My Location ---------------------------------------------------------------------------------


class LocationRequest(BaseModel):
    psgc_code: str = Field(min_length=1, max_length=20)


@router.patch("/location")
def change_location(body: LocationRequest, user: CurrentUser = Depends(require(FARMER))):
    """changeLocation(province, city): the city must be one of the listed locations."""
    location = locations.get(body.psgc_code)
    if location is None:
        raise HTTPException(status_code=400, detail={"code": "invalid_location", "message": "Please choose your city or municipality."})
    users.update(user.user_id, {"psgc_code": body.psgc_code})
    sms_subscriptions.follow_account(user.user_id, {"psgc_code": body.psgc_code})  # SMS alerts follow the new place
    return {
        "message": LOCATION_CHANGED,
        "location": {k: location[k] for k in ("psgc_code", "province", "city_municipality")},
    }


# --- Notifications ---------------------------------------------------------------------------------

FARMER_TYPES = ("harvest_reminders", "weather_alerts", "planting_season_updates", "new_crop_alerts", "suggestion_results")
ADMIN_TYPES = ("admin_crop_changes", "admin_undone_changes", "admin_new_suggestions")


class NotificationsRequest(BaseModel):
    harvest_reminders: bool | None = None
    weather_alerts: bool | None = None
    planting_season_updates: bool | None = None
    new_crop_alerts: bool | None = None
    suggestion_results: bool | None = None
    admin_crop_changes: bool | None = None
    admin_undone_changes: bool | None = None
    admin_new_suggestions: bool | None = None


@router.patch("/notifications", status_code=204)
def set_notifications(body: NotificationsRequest, user: CurrentUser = Depends(require(FARMER))):
    fields = body.model_dump(exclude_none=True)
    if any(name in ADMIN_TYPES for name in fields) and ADMIN not in user.feature_roles():
        raise HTTPException(status_code=403, detail="You do not have access to this feature.")
    if fields:
        notification_settings.save(user.user_id, fields)


# --- Language, text size, offline setting -----------------------------------------------------------


class PreferencesRequest(BaseModel):
    language: Literal["English", "Cebu-Bisaya"] | None = None
    text_size: Literal["Normal", "Large"] | None = None
    offline_setting: Literal["Ask me each time", "Always save offline", "Never save offline"] | None = None


@router.patch("/preferences", status_code=204)
def save_preferences(body: PreferencesRequest, user: CurrentUser = Depends(require(FARMER))):
    fields = body.model_dump(exclude_none=True)
    if fields:
        users.update(user.user_id, fields)
    if body.language:  # SMS alerts follow the app's language
        sms_subscriptions.follow_account(user.user_id, {"language": sms_texts.language_code(body.language)})


# --- Offline Library ------------------------------------------------------------------------------


class OfflineRequest(BaseModel):
    available_offline: bool


@router.patch("/offline/saved/{saved_id}", status_code=204)
def set_saved_crop_offline(saved_id: int, body: OfflineRequest, user: CurrentUser = Depends(require(FARMER))):
    saved = saved_crops.get(saved_id)
    if saved is None or saved["user_id"] != user.user_id:
        raise HTTPException(status_code=404, detail={"code": "not_found", "message": "This crop is not in your Saved Crops."})
    saved_crops.set_available_offline(saved_id, body.available_offline)


@router.patch("/offline/my-crops/{entry_id}", status_code=204)
def set_my_crop_offline(entry_id: int, body: OfflineRequest, user: CurrentUser = Depends(require(FARMER))):
    own_entry_or_404(entry_id, user)
    my_crops.update(entry_id, {"available_offline": body.available_offline})


@router.post("/offline/remove-all", status_code=204)
def remove_all_offline(user: CurrentUser = Depends(require(FARMER))):
    """removeAll(): no crop is kept offline any more; Saved Crops, My Crops and calendar dates stay."""
    saved_crops.set_all_offline(user.user_id, False)
    my_crops.set_all_offline(user.user_id, False)


# --- Admin profile --------------------------------------------------------------------------------


class ProfileRequest(BaseModel):
    first_name: str = Field(min_length=1, max_length=80)
    last_name: str = Field(min_length=1, max_length=80)
    office_or_organization: str = Field(min_length=1, max_length=160)
    position: str = Field(min_length=1, max_length=120)
    prc_number: str | None = Field(default=None, max_length=40)


@router.patch("/profile")
def edit_profile(body: ProfileRequest, user: CurrentUser = Depends(require(ADMIN))):
    fields = {key: (value.strip() if isinstance(value, str) else value) for key, value in body.model_dump().items()}
    fields["prc_number"] = fields["prc_number"] or None
    users.update(user.user_id, fields)
    tell_master_admins(f"{fields['first_name']} {fields['last_name']} updated their admin profile.")
    return {"profile": fields}


# --- Delete account -------------------------------------------------------------------------------


@router.delete("/account", status_code=204)
def delete_account(user: CurrentUser = Depends(require(FARMER))):
    if user.role == ADMIN:
        tell_master_admins(f"{users.display_name(user.user_id)} deleted their admin account.")
    users.delete_account(user.user_id)


# --- Change phone number (UC13 "The User Manages Their Account") ------------------------------------


class NewPhoneRequest(BaseModel):
    phone_number: str = Field(max_length=30)


class NewPhoneCodeRequest(BaseModel):
    phone_number: str = Field(max_length=30)
    code: str = Field(max_length=10)


def new_number_or_fail(raw: str, account: dict) -> str:
    """The new number must be a valid PH mobile number, not the current one, and have no account."""
    phone = valid_phone_or_fail(raw)
    if phone == account.get("phone_number"):
        raise fail("same_number", 400, "This is already your number.")
    if users.find_by_phone(phone):
        raise fail("number_taken", 409, "This number already has an account.")
    return phone


@router.post("/phone/send-code")
def send_new_phone_code(body: NewPhoneRequest, user: CurrentUser = Depends(require(FARMER))):
    """changePhoneNumber(): text a code to the new number (the account keeps the old one until it is right)."""
    account = users.get(user.user_id) or {}
    phone = new_number_or_fail(body.phone_number, account)
    stop_if_locked(account)
    current = otp.now()
    if account.get("otp_code") and otp.resend_wait_left(otp.parse_time(account.get("otp_expires_at")), current) > 0:
        raise fail("resend_too_soon", 429, "Please wait before asking for a new code.")
    try:
        code = otp.text_code(phone, account.get("language"), user.user_id)
    except otp.OtpError as error:
        raise fail(error.code, error.status, error.message)
    users.update(user.user_id, {"otp_code": otp.code_hash(phone, code),
                                "otp_expires_at": (current + otp.CODE_LIFETIME).isoformat()})
    return {"sent_to": phone, "resend_wait_seconds": otp.RESEND_WAIT_SECONDS}


@router.post("/phone/verify")
def verify_new_phone(body: NewPhoneCodeRequest, user: CurrentUser = Depends(require(FARMER))):
    """Right code: the login and the account use the new number from now on."""
    account = users.get(user.user_id) or {}
    phone = new_number_or_fail(body.phone_number, account)
    stop_if_locked(account)
    if not otp.is_right_code(account.get("otp_code"), otp.parse_time(account.get("otp_expires_at")),
                             phone, body.code, otp.now()):
        tries, locked_until = otp.after_wrong_try(account.get("wrong_otp_tries") or 0, otp.now())
        users.update(user.user_id, {"wrong_otp_tries": tries,
                                    "locked_until": locked_until.isoformat() if locked_until else None})
        if locked_until:
            raise fail("locked", 423, "Too many wrong tries", locked_until=locked_until.isoformat())
        raise fail("wrong_code", 400, "Wrong or expired code.", tries_left=otp.MAX_WRONG_TRIES - tries)

    old_phone = account.get("phone_number")
    get_client().auth.admin.update_user_by_id(user.user_id, {"phone": phone, "phone_confirm": True})
    users.update(user.user_id, {"phone_number": phone, "otp_code": None, "otp_expires_at": None,
                                "wrong_otp_tries": 0, "locked_until": None})
    sms_moved = False
    subscription = sms_subscriptions.latest_for_user(user.user_id)
    if subscription and subscription.get("is_active") and subscription.get("phone_number") == old_phone:
        try:
            sms_subscriptions.update(subscription["subscription_id"], {"phone_number": phone})
            sms_moved = True
        except Exception:  # noqa: BLE001  (e.g. the new number already gets SAKA texts for someone else)
            log.exception("SMS alerts of %s could not move to the new number", user.user_id)
    return {"phone_number": phone, "sms_moved": sms_moved}
