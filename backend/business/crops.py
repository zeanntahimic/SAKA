"""Crop Information Management Subsystem: Crop Database Management Function (UC6, CLAUDE.md "Crops").

An Active admin adds, edits, hides or unhides ("Show to farmers") and deletes crops, and sets the photo.
Rules:
  * Required: name_english, name_filipino, name_cebuano, crop_type, best_season, planting_season_start
    (month 1-12), days_to_harvest (whole number > 0). Optional: local_names, description_english, description_cebuano,
    ideal_temp_min / ideal_temp_max (both or neither, min < max), max_rainfall (mm/day, >= 0).
    Missing or invalid fields come back by name so the app can highlight them.
  * A name used by another crop -> "Crop already exists."
  * Every add / edit / hide / unhide / delete goes to change_log (old and new details; a delete keeps
    the whole crop as old details, so the Master Admin's Undo (UC14) can restore it).
  * A crop in any farmer's My Crops cannot be deleted (409 "in_my_crops": hide it instead).
    Deleting removes it from Saved Crops and saved AI plans (done by the database).
  * All other Active admins are notified (admin_crop_changes).
  * New visible crop -> "New Crop Alert!" to farmers (new_crop_alerts).
  * days_to_harvest changed -> every My Crops entry of the crop gets new dates and reminders,
    and its owner is told (harvest_reminders).
  * Two admins editing: the app sends the last_updated it saw; if the crop changed since, the
    later admin gets the latest version to review (409 "changed_by_other").
  * Photo (PUT /crops/{id}/photo): JPG or PNG, at most 2 MB, with photo_source (who took it / the
    license). Stored in Supabase Storage under a new name each time (old files stay for Undo); logged as
    an edit of photo / photo_source. DELETE /crops/{id}/photo removes it from the crop.
  * Crop Database list (wf_11, added 9 Dec 2026): GET /crops/in-my-crops gives how many My Crops
    entries each crop has ("In 3 My Crops", so admins see why Delete is refused), and
    POST /crops/{id}/visibility hides or unhides a crop straight from the list (same log and alerts).
"""

import base64
import binascii
import time
from datetime import date, datetime

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from access import ADMIN, CurrentUser, require
from business import harvest_notifications, sms_alerts, suggestions
from business.my_crops import early_share, harvest_dates
from business.notifications import notify
from data import change_log, crop_photos, crops, my_crops, users
from services import clock, push_texts

router = APIRouter(prefix="/crops", tags=["crop database"])

CROP_TYPES = ("Cereals", "Vegetables", "Root crops", "Fruits")
SEASONS = ("Rainy", "Dry", "Both")
NAME_FIELDS = ("name_english", "name_filipino", "name_cebuano")
EDITABLE = (
    *NAME_FIELDS,
    "local_names",
    "description_english",
    "description_cebuano",
    "crop_type",
    "best_season",
    "planting_season_start",
    "days_to_harvest",
    "ideal_temp_min",
    "ideal_temp_max",
    "max_rainfall",
    "is_hidden",
)
ALREADY_EXISTS = "Crop already exists."
IN_MY_CROPS = "This crop is in a farmer's My Crops. Hide it instead."
CHECK_FIELDS = "Please check the highlighted details."
PHOTO_MAX_BYTES = 2 * 1024 * 1024
PHOTO_TYPES = {bytes([0xFF, 0xD8, 0xFF]): ("jpg", "image/jpeg"), bytes([0x89]) + b"PNG": ("png", "image/png")}  # first bytes of the file


class CropInput(BaseModel):
    """Loose on purpose: the checks below name every wrong field at once."""

    name_english: str | None = None
    name_filipino: str | None = None
    name_cebuano: str | None = None
    local_names: list[str] = []
    description_english: str | None = None
    description_cebuano: str | None = None
    crop_type: str | None = None
    best_season: str | None = None
    planting_season_start: int | None = None
    days_to_harvest: float | None = None
    ideal_temp_min: float | None = None
    ideal_temp_max: float | None = None
    max_rainfall: float | None = None
    is_hidden: bool = False


class CropAdd(CropInput):
    # Set when the admin tapped "Approve and add" on a crop request (UC7): those suggestions are
    # approved once the crop is saved.
    suggestion_ids: list[int] = []


class CropEdit(CropInput):
    # The crop's last_updated when the admin opened it (for the "two admins editing" check).
    last_updated: str


def clean(body: CropInput) -> dict:
    """The crop's details, tidied (spaces trimmed, empty optional text -> None)."""

    def text(value: str | None) -> str | None:
        value = (value or "").strip()
        return value or None

    return {
        "name_english": text(body.name_english),
        "name_filipino": text(body.name_filipino),
        "name_cebuano": text(body.name_cebuano),
        "local_names": [name.strip() for name in body.local_names if name.strip()],
        "description_english": text(body.description_english),
        "description_cebuano": text(body.description_cebuano),
        "crop_type": body.crop_type,
        "best_season": body.best_season,
        "planting_season_start": body.planting_season_start,
        "days_to_harvest": normalized(body.days_to_harvest),  # 35.0 -> 35; 30.5 stays and is refused
        "ideal_temp_min": normalized(body.ideal_temp_min),
        "ideal_temp_max": normalized(body.ideal_temp_max),
        "max_rainfall": normalized(body.max_rainfall),
        "is_hidden": body.is_hidden,
    }


def problems(crop: dict) -> dict[str, str]:
    """{field: "required" | "invalid"}: every missing or invalid field."""
    found: dict[str, str] = {}
    for field in NAME_FIELDS:
        if not crop[field]:
            found[field] = "required"
    for field, allowed in (("crop_type", CROP_TYPES), ("best_season", SEASONS)):
        if not crop[field]:
            found[field] = "required"
        elif crop[field] not in allowed:
            found[field] = "invalid"
    month = crop["planting_season_start"]
    if month is None:
        found["planting_season_start"] = "required"
    elif not 1 <= month <= 12:
        found["planting_season_start"] = "invalid"
    days = crop["days_to_harvest"]
    if days is None:
        found["days_to_harvest"] = "required"
    elif not isinstance(days, int) or days <= 0:
        found["days_to_harvest"] = "invalid"
    low, high = crop["ideal_temp_min"], crop["ideal_temp_max"]
    if (low is None) != (high is None):
        found["ideal_temp_min" if low is None else "ideal_temp_max"] = "required"
    elif low is not None and low >= high:
        found["ideal_temp_max"] = "invalid"  # min must be below max
    if crop["max_rainfall"] is not None and crop["max_rainfall"] < 0:
        found["max_rainfall"] = "invalid"
    return found


def duplicate_names(crop: dict, own_id: int | None = None) -> dict[str, str]:
    """Names this crop shares with another crop (any of its three names, any letter case)."""
    taken = {}
    for other in crops.names():
        if other["crop_id"] == own_id:
            continue
        for name in (other["name_english"], other["name_filipino"], other["name_cebuano"]):
            taken[name.strip().lower()] = other["crop_id"]
    return {field: "duplicate" for field in NAME_FIELDS if crop[field] and crop[field].lower() in taken}


def check(crop: dict, own_id: int | None = None) -> None:
    found = problems(crop)
    if found:
        raise HTTPException(status_code=400, detail={"code": "invalid_crop", "message": CHECK_FIELDS, "fields": found})
    duplicates = duplicate_names(crop, own_id)
    if duplicates:
        raise HTTPException(status_code=409, detail={"code": "crop_exists", "message": ALREADY_EXISTS, "fields": duplicates})


def log(admin: CurrentUser, crop_id: int, action: str, old: dict | None, new: dict | None) -> None:
    change_log.add({"admin_id": admin.user_id, "crop_id": crop_id, "action": action, "old_details": old, "new_details": new})


def tell_other_admins(admin: CurrentUser, crop_id: int, message: str, ceb_key: str | None = None,
                      crop: dict | None = None) -> None:
    """message: English. ceb_key ("add", "edit", ...): the Cebuano text cropChanged.<key> for Cebuano users."""
    ceb = None
    if ceb_key:
        ceb = (push_texts.text("cropChanged.title"),
               push_texts.text(f"cropChanged.{ceb_key}", admin=users.display_name(admin.user_id), crop=push_texts.name(crop)))
    for admin_id in users.active_admin_ids():
        if admin_id != admin.user_id:
            notify(admin_id, "admin crop change", "admin_crop_changes", "Crop database changed", message,
                   open_target="/admin/crop-database", source_type="crops", source_id=crop_id, ceb=ceb)


def details(row: dict) -> dict:
    """The parts of a crop row kept in the change log."""
    return {field: row.get(field) for field in EDITABLE}


@router.post("")
def add_crop(body: CropAdd, admin: CurrentUser = Depends(require(ADMIN))):
    """Admin adds a crop (also through "Approve and add" on a crop request)."""
    crop = clean(body)
    check(crop)
    approved = suggestions.check_can_approve(body.suggestion_ids) if body.suggestion_ids else []
    saved = crops.add(crop)
    log(admin, saved["crop_id"], "add", None, details(saved))
    who = users.display_name(admin.user_id)
    tell_other_admins(admin, saved["crop_id"], f"{who} added {saved['name_english']}.", "add", saved)
    if approved:
        suggestions.approve(approved, saved, admin)
    suggested_by = {row["farmer_id"] for row in approved}  # already told "Your suggested crop ... was added."
    if not saved["is_hidden"]:
        for user_id in users.ids_for_farmer_features():
            if user_id in suggested_by:
                continue
            notify(user_id, "new crop", "new_crop_alerts", "New Crop Alert!",
                   f"New Crop Alert! {saved['name_english']} is now in SAKA.",
                   open_target=f"/farmer/crops/{saved['crop_id']}", source_type="crops", source_id=saved["crop_id"],
                   ceb=push_texts.pair("newCrop", crop=push_texts.name(saved)))
    return {"crop": saved}


@router.get("/in-my-crops")
def in_my_crops_counts(admin: CurrentUser = Depends(require(ADMIN))):
    """How many My Crops entries each crop has: {crop_id: count}. Totals only, no farmers."""
    counts: dict[int, int] = {}
    for row in my_crops.crop_places():
        counts[row["crop_id"]] = counts.get(row["crop_id"], 0) + 1
    return counts


class VisibilityRequest(BaseModel):
    is_hidden: bool


@router.post("/{crop_id}/visibility")
def set_visibility(crop_id: int, body: VisibilityRequest, admin: CurrentUser = Depends(require(ADMIN))):
    """Hide or Unhide on the Crop Database list. Hidden crops leave search and the library; they stay
    in My Crops, and Saved Crops shows "No longer available"."""
    current = crops.get(crop_id)
    if current is None:
        raise HTTPException(status_code=404, detail={"code": "crop_not_found", "message": "This crop is not in the database."})
    if bool(current["is_hidden"]) == body.is_hidden:
        return {"crop": current}
    saved = crops.update(crop_id, {"is_hidden": body.is_hidden})
    action = "hide" if body.is_hidden else "unhide"
    log(admin, crop_id, action, {"is_hidden": current["is_hidden"]}, {"is_hidden": body.is_hidden})
    who = users.display_name(admin.user_id)
    tell_other_admins(admin, crop_id, f"{who} {'hid' if body.is_hidden else 'unhid'} {saved['name_english']}.",
                      "hide" if body.is_hidden else "unhide", saved)
    return {"crop": saved}


@router.patch("/{crop_id}")
def edit_crop(crop_id: int, body: CropEdit, admin: CurrentUser = Depends(require(ADMIN))):
    """Admin updates a crop (and/or hides or unhides it with "Show to farmers")."""
    current = crops.get(crop_id)
    current = dict(current) if current else None  # a copy: the old details must survive the update
    if current is None:
        raise HTTPException(status_code=404, detail={"code": "crop_not_found", "message": "This crop is not in the database."})
    if not same_time(current["last_updated"], body.last_updated):
        raise HTTPException(
            status_code=409,
            detail={
                "code": "changed_by_other",
                "message": "Another admin changed this crop. Please review the latest version.",
                "crop": current,
            },
        )

    crop = clean(body)
    check(crop, own_id=crop_id)
    changed = {field: crop[field] for field in EDITABLE if crop[field] != normalized(current.get(field))}
    if not changed:
        return {"crop": current}

    saved = crops.update(crop_id, changed)
    who = users.display_name(admin.user_id)
    hide_change = changed.pop("is_hidden", None)
    if changed:
        log(admin, crop_id, "edit", {field: current.get(field) for field in changed}, changed)
        tell_other_admins(admin, crop_id, f"{who} edited {saved['name_english']}.", "edit", saved)
    if hide_change is not None:
        action = "hide" if hide_change else "unhide"
        log(admin, crop_id, action, {"is_hidden": current["is_hidden"]}, {"is_hidden": hide_change})
        tell_other_admins(admin, crop_id, f"{who} {'hid' if hide_change else 'unhid'} {saved['name_english']}.",
                          "hide" if hide_change else "unhide", saved)
    if "days_to_harvest" in changed:
        recalculate_harvest_dates(saved)
    return {"crop": saved}


@router.delete("/{crop_id}")
def delete_crop(crop_id: int, admin: CurrentUser = Depends(require(ADMIN))):
    """Admin deletes a crop (wf_11a). Refused while the crop is in anyone's My Crops."""
    current = crops.get(crop_id)
    if current is None:
        raise HTTPException(status_code=404, detail={"code": "crop_not_found", "message": "This crop is not in the database."})
    in_use = HTTPException(status_code=409, detail={"code": "in_my_crops", "message": IN_MY_CROPS})
    if my_crops.for_crop(crop_id):
        raise in_use
    try:
        crops.delete(crop_id)
    except crops.CropInUse:  # a farmer added it to My Crops just now
        raise in_use
    log(admin, crop_id, "delete", dict(current), None)
    who = users.display_name(admin.user_id)
    tell_other_admins(admin, crop_id, f"{who} deleted {current['name_english']}.", "delete", current)
    return {"deleted": crop_id}


def normalized(value):
    """Database numbers may come back as 25.0 where the app sent 25; compare them as the same."""
    if isinstance(value, float) and value.is_integer():
        return int(value)
    return value


def same_time(saved: str, seen: str) -> bool:
    """Is this the same moment? (The two texts may be written differently, e.g. "Z" or "+00:00".)"""
    try:
        return datetime.fromisoformat(saved) == datetime.fromisoformat(seen)
    except ValueError:
        return saved == seen


def recalculate_harvest_dates(crop: dict) -> int:
    """days_to_harvest changed: new dates and reminders for every My Crops entry, and tell each owner."""
    today = clock.today()
    share = early_share()
    entries = my_crops.for_crop(crop["crop_id"])
    harvest_by_user: dict[str, date] = {}
    for entry in entries:
        dates = harvest_dates(date.fromisoformat(entry["planting_date"]), crop["days_to_harvest"], share)
        updated = my_crops.update(entry["entry_id"], dates)
        harvest_notifications.schedule_for_entry(updated, today)
        harvest = date.fromisoformat(dates["estimated_harvest_date"])
        notify(entry["user_id"], "harvest date changed", "harvest_reminders", "Harvest date changed",
               f"The harvest time of {crop['name_english']} was updated. New estimated harvest date: {harvest_notifications.short_date(harvest)}.",
               open_target="/farmer/my-crops", source_type="my_crops", source_id=entry["entry_id"],
               ceb=push_texts.pair("harvestChanged", crop=push_texts.name(crop), date=push_texts.short_date(harvest)))
        harvest_by_user[entry["user_id"]] = max(harvest, harvest_by_user.get(entry["user_id"], harvest))
    if harvest_by_user:
        sms_alerts.in_background(sms_alerts.harvest_date_changed_copies, crop, harvest_by_user)
    return len(entries)


# --- Photo -------------------------------------------------------------------------------------


class PhotoInput(BaseModel):
    # The picture as base64 text (the app reads it with expo-image-picker). Empty = keep the photo and
    # change only photo_source.
    image_base64: str | None = None
    photo_source: str = ""


def photo_problems(data: bytes | None, source: str, has_photo: bool) -> dict[str, str]:
    """{field: problem} for the photo form."""
    found = {}
    if data is not None:
        if not any(data.startswith(start) for start in PHOTO_TYPES):
            found["photo"] = "invalid_type"
        elif len(data) > PHOTO_MAX_BYTES:
            found["photo"] = "too_big"
    elif not has_photo:
        found["photo"] = "required"
    if not source.strip():
        found["photo_source"] = "required"
    return found


def photo_type(data: bytes) -> tuple[str, str]:
    return next(kind for start, kind in PHOTO_TYPES.items() if data.startswith(start))


@router.put("/{crop_id}/photo")
def set_crop_photo(crop_id: int, body: PhotoInput, admin: CurrentUser = Depends(require(ADMIN))):
    """Add or replace the crop's photo (JPG or PNG, at most 2 MB) and its source."""
    current = crops.get(crop_id)
    if current is None:
        raise HTTPException(status_code=404, detail={"code": "crop_not_found", "message": "This crop is not in the database."})
    data = None
    if body.image_base64:
        try:
            data = base64.b64decode(body.image_base64.split(",")[-1], validate=True)
        except (binascii.Error, ValueError):
            data = b""
    found = photo_problems(data, body.photo_source, bool(current.get("photo")))
    if found:
        raise HTTPException(status_code=400, detail={"code": "invalid_photo", "message": CHECK_FIELDS, "fields": found})

    changes = {"photo_source": body.photo_source.strip()}
    if data is not None:
        extension, content_type = photo_type(data)
        name = f"crop-{crop_id}-{int(time.time())}.{extension}"  # a new name: phones do not show an old copy
        crop_photos.upload(name, data, content_type)
        changes["photo"] = name
    changes = {field: value for field, value in changes.items() if value != current.get(field)}
    if not changes:
        return {"crop": current}
    saved = crops.update(crop_id, changes)
    log(admin, crop_id, "edit", {field: current.get(field) for field in changes}, changes)
    tell_other_admins(admin, crop_id, f"{users.display_name(admin.user_id)} changed the photo of {saved['name_english']}.", "photo", saved)
    return {"crop": saved}


@router.delete("/{crop_id}/photo")
def remove_crop_photo(crop_id: int, admin: CurrentUser = Depends(require(ADMIN))):
    """Take the photo off the crop (the file stays in Storage, so Undo can bring it back)."""
    current = crops.get(crop_id)
    if current is None:
        raise HTTPException(status_code=404, detail={"code": "crop_not_found", "message": "This crop is not in the database."})
    if not current.get("photo"):
        return {"crop": current}
    old = {"photo": current.get("photo"), "photo_source": current.get("photo_source")}
    saved = crops.update(crop_id, {"photo": None, "photo_source": None})
    log(admin, crop_id, "edit", old, {"photo": None, "photo_source": None})
    tell_other_admins(admin, crop_id, f"{users.display_name(admin.user_id)} removed the photo of {saved['name_english']}.", "photoRemoved", saved)
    return {"crop": saved}
