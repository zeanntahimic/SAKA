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
Change phone number comes later (team decision 6 Dec 2026).
"""

from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from access import ADMIN, FARMER, CurrentUser, require
from business.my_crops import own_entry_or_404
from business.notifications import notify
from data import locations, my_crops, notification_settings, saved_crops, sms_subscriptions, users
from services import sms_texts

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
