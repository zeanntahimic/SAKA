"""Crop Tracking and Calendar Subsystem: My Crops Tracking Function (UC4, CLAUDE.md section 5 "My Crops").

Rules:
  * Planting date must not be empty or in the future -> "Please enter a valid planting date".
  * estimated_harvest_date = planting_date + days_to_harvest.
  * early_harvest_start = start of the last 15% of the harvest time (app_config "early_harvest_share").
  * Harvest date already passed when added -> "This crop should already be ready to harvest." (still added).
  * Auto-clear: a warning 23 days after the harvest date, removal on auto_clear_date
    (harvest date + 30 days). "Keep Tracking" moves auto_clear_date to 30 days from that day.
  * The same crop can be added more than once (separate entries).

The app reads its own entries straight from Supabase; every change goes through these routes.
Harvest reminders are scheduled here (business/harvest_notifications.py); the 6:00 AM warning push
and the daily auto-clear run in business/daily_jobs.py (UC5).
"""

import math
from datetime import date, timedelta

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from access import FARMER, CurrentUser, require
from business import harvest_notifications, usage
from data import app_config, crops, my_crops, usage_events
from services import clock

router = APIRouter(prefix="/my-crops", tags=["my crops"])

DEFAULT_EARLY_HARVEST_SHARE = 0.15  # used only if app_config has no value
WARNING_DAYS_AFTER_HARVEST = 23
CLEAR_DAYS_AFTER_HARVEST = 30
KEEP_TRACKING_DAYS = 30

INVALID_DATE = "Please enter a valid planting date"
ALREADY_READY = "This crop should already be ready to harvest."

# Status values (My Crop Entry state diagram). The screens work out "early-harvest window",
# "ready" and "auto-clear warning" from the dates; the stored status only marks Keep Tracking.
GROWING = "Growing"
KEEPING_TRACK = "Keeping Track"


def harvest_dates(planting_date: date, days_to_harvest: int, early_share: float) -> dict:
    """The dates saved with a My Crops entry."""
    harvest = planting_date + timedelta(days=days_to_harvest)
    # The early-harvest window is the last `early_share` of the growing time, rounded up to whole days.
    early_start = harvest - timedelta(days=math.ceil(days_to_harvest * early_share))
    return {
        "planting_date": planting_date.isoformat(),
        "estimated_harvest_date": harvest.isoformat(),
        "early_harvest_start": early_start.isoformat(),
        "auto_clear_date": (harvest + timedelta(days=CLEAR_DAYS_AFTER_HARVEST)).isoformat(),
    }


def warning_date(estimated_harvest_date: date) -> date:
    """The day the "Did you harvest...?" warning is sent."""
    return estimated_harvest_date + timedelta(days=WARNING_DAYS_AFTER_HARVEST)


def check_planting_date(planting_date: date | None, today: date) -> date:
    if planting_date is None or planting_date > today:
        raise HTTPException(status_code=400, detail={"code": "invalid_planting_date", "message": INVALID_DATE})
    return planting_date


def early_share() -> float:
    return app_config.get_number("early_harvest_share") or DEFAULT_EARLY_HARVEST_SHARE


def own_entry_or_404(entry_id: int, user: CurrentUser) -> dict:
    entry = my_crops.get(entry_id)
    if entry is None or entry["user_id"] != user.user_id:
        raise HTTPException(status_code=404, detail={"code": "not_found", "message": "This crop is not in your My Crops."})
    return entry


def record(event_type: str, crop_id: int, psgc_code: str | None) -> None:
    usage_events.add(event_type=event_type, crop_id=crop_id, psgc_code=psgc_code, search_text=None)


class AddRequest(BaseModel):
    crop_id: int
    planting_date: date | None = None
    available_offline: bool = False


class EditDateRequest(BaseModel):
    planting_date: date | None = None


@router.post("")
def add_planted_crop(body: AddRequest, user: CurrentUser = Depends(require(FARMER))):
    """Farmer adds a planted crop to My Crops."""
    today = clock.today()
    planting_date = check_planting_date(body.planting_date, today)
    crop = crops.get(body.crop_id)
    if crop is None or crop["is_hidden"]:
        raise HTTPException(status_code=404, detail={"code": "crop_not_found", "message": "This crop is not available right now."})

    dates = harvest_dates(planting_date, crop["days_to_harvest"], early_share())
    entry = my_crops.add(
        {
            "user_id": user.user_id,
            "crop_id": crop["crop_id"],
            "status": GROWING,
            "available_offline": body.available_offline,
            **dates,
        }
    )
    harvest_notifications.schedule_for_entry(entry, today)
    record(usage.ADD_TO_MY_CROPS, crop["crop_id"], user.psgc_code)
    already_ready = date.fromisoformat(dates["estimated_harvest_date"]) < today
    return {"entry": entry, "already_ready": already_ready, "message": ALREADY_READY if already_ready else None}


@router.patch("/{entry_id}")
def edit_planting_date(entry_id: int, body: EditDateRequest, user: CurrentUser = Depends(require(FARMER))):
    """Farmer corrects the planting date: every date is worked out again."""
    entry = own_entry_or_404(entry_id, user)
    today = clock.today()
    planting_date = check_planting_date(body.planting_date, today)
    crop = crops.get(entry["crop_id"])
    dates = harvest_dates(planting_date, crop["days_to_harvest"], early_share())
    updated = my_crops.update(entry_id, {**dates, "status": GROWING})
    harvest_notifications.schedule_for_entry(updated, today)
    already_ready = date.fromisoformat(dates["estimated_harvest_date"]) < today
    return {"entry": updated, "already_ready": already_ready, "message": ALREADY_READY if already_ready else None}


@router.post("/{entry_id}/harvested", status_code=204)
def mark_harvested(entry_id: int, user: CurrentUser = Depends(require(FARMER))):
    """Harvested: removed from My Crops without asking, counted as harvested."""
    entry = own_entry_or_404(entry_id, user)
    my_crops.delete(entry_id)
    record(usage.HARVESTED, entry["crop_id"], user.psgc_code)


@router.delete("/{entry_id}", status_code=204)
def remove(entry_id: int, user: CurrentUser = Depends(require(FARMER))):
    """Remove (the app asks first): the planting date and progress are lost."""
    entry = own_entry_or_404(entry_id, user)
    my_crops.delete(entry_id)
    record(usage.REMOVED, entry["crop_id"], user.psgc_code)


@router.post("/{entry_id}/keep-tracking")
def keep_tracking(entry_id: int, user: CurrentUser = Depends(require(FARMER))):
    """Answer to the auto-clear warning: keep it for 30 more days from today."""
    entry = own_entry_or_404(entry_id, user)
    today = clock.today()
    if today < warning_date(date.fromisoformat(entry["estimated_harvest_date"])):
        raise HTTPException(
            status_code=400,
            detail={"code": "too_early", "message": "This crop is not due to be cleared yet."},
        )
    new_date = today + timedelta(days=KEEP_TRACKING_DAYS)
    return {"entry": my_crops.update(entry_id, {"auto_clear_date": new_date.isoformat(), "status": KEEPING_TRACK})}


# ---------------------------------------------------------------------------
# Daily jobs (run at 6:00 AM by business/daily_jobs.py)
# ---------------------------------------------------------------------------


def entries_to_warn(today: date) -> list[dict]:
    """Entries that get the "Did you harvest...?" warning today (23 days after the harvest date)."""
    return my_crops.harvest_on(today - timedelta(days=WARNING_DAYS_AFTER_HARVEST))


def auto_clear(today: date) -> list[dict]:
    """Remove every entry whose auto_clear_date has arrived; count each as auto-cleared.
    Returns the removed entries, so the caller can tell their owners by push."""
    due = my_crops.due_for_auto_clear(today)
    for entry in due:
        my_crops.delete(entry["entry_id"])
        city = (entry.get("users") or {}).get("psgc_code")
        record(usage.AUTO_CLEARED, entry["crop_id"], city)
    return due
