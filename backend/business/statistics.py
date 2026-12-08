"""Usage Statistics Subsystem: Statistics and Reports Function (UC16; Final Project Documentation
Figures 16.2.1-16.2.3, 31, 83, 84, 100).

  * updateDailyTotals(): once a day (6:00 AM run) the usage_events are added up per crop and per
    location for each period (this week, this month, this year, all time), together with how many
    crops are in Saved Crops and My Crops now and how many farmers and SMS subscribers each
    city/municipality has. Saved in usage_statistics. Since 9 Dec 2026 (C34) the same totals are also
    made again whenever the Statistics page or a report is opened, so the numbers are always current.
  * viewStatistics(period) / filterByLocation(psgcCode): GET /statistics (Active admins, Master Admin).
    Most-viewed and most-planted crops, searches with no results, farmers and SMS subscribers per
    city/municipality, and a table of crops. No data -> "No data for this period yet."
  * getCropDetails(cropId): GET /statistics/crops/{crop_id}.
  * Download report: POST /statistics/report (PDF or CSV) gives a one-time link that the phone's
    browser opens to download the file (services/reports.py makes it).
Privacy: totals only, never a name or phone number; any count from 1 to 4 is shown as "fewer than 5"
(totals are saved as they are; hideSmallCounts() is applied whenever they are shown or exported).
"""

import secrets
import time
from datetime import date, datetime, timedelta, timezone
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import Response
from pydantic import BaseModel

from access import ADMIN, MASTER_ADMIN, CurrentUser, require
from business import usage
from data import crops, locations, my_crops, saved_crops, sms_subscriptions, usage_events, usage_statistics, users
from services import clock, reports

router = APIRouter(prefix="/statistics", tags=["UC16 Usage Statistics"])

# Period keys the app sends -> the period names saved in usage_statistics.period
PERIODS = {"week": "this week", "month": "this month", "year": "this year", "all": "all time"}
PeriodKey = Literal["week", "month", "year", "all"]

# usage_events.event_type -> the count it adds to
EVENT_COUNTS = {
    usage.CROP_VIEW: "views",
    usage.ADD_TO_MY_CROPS: "planted",
    usage.HARVESTED: "harvested",
    usage.REMOVED: "removed",
    usage.AUTO_CLEARED: "auto_cleared",
    usage.WEATHER_CHECK: "weather_checks",
    usage.PLANTING_PLAN: "plans",
}
NOW_COUNTS = ("saved_now", "my_crops_now")  # how many are in Saved Crops / My Crops on the day of the totals
COUNT_NAMES = ["views", "saved_now", "my_crops_now", "planted", "harvested", "removed", "auto_cleared",
               "weather_checks", "plans"]

FEWER_THAN_5 = "fewer than 5"
NO_DATA = "No data for this period yet."
TOP_CROPS = 5        # most-viewed and most-planted lists
NOT_FOUND_LIST = 10  # "Searched but not found"
REPORT_LINK_SECONDS = 300


# ---------------------------------------------------------------------------
# Rules (no database here, so they are easy to test)
# ---------------------------------------------------------------------------

def period_start(period: str, today: date) -> date | None:
    """First day of the period. This week starts on Monday. None = all time."""
    if period == "this week":
        return today - timedelta(days=today.weekday())
    if period == "this month":
        return today.replace(day=1)
    if period == "this year":
        return today.replace(month=1, day=1)
    return None


def hide_small_count(count: int) -> int | str:
    """hideSmallCounts(): 1 to 4 becomes "fewer than 5". 0 and 5 or more are shown as they are."""
    return FEWER_THAN_5 if 0 < count < 5 else count


def in_period(events: list[dict], start: date | None, location: str | None) -> list[dict]:
    """Events from `start` on (None = all time), in one city/municipality (None = all of Cebu)."""
    start_text = start.isoformat() if start else None
    return [
        event for event in events
        if (start_text is None or str(event["event_date"]) >= start_text)
        and (location is None or event.get("psgc_code") == location)
    ]


def compute_daily_totals(events: list[dict], saved_now: list[dict], my_crops_now: list[dict],
                         farmers: dict[str, int], subscribers: dict[str, int], location: str | None) -> dict:
    """computeDailyTotals(): one usage_statistics row (without period and location_filter).
    `events` are already the period's events for this place; saved_now / my_crops_now are
    {"crop_id", "psgc_code"} rows of everyone (filtered here by place)."""
    per_crop: dict[str, dict[str, int]] = {}
    summary = dict.fromkeys(COUNT_NAMES, 0)
    searches: dict[str, int] = {}

    def add(crop_id, name: str) -> None:
        summary[name] += 1
        if crop_id is not None:  # empty when the crop was deleted: counted in the total only
            per_crop.setdefault(str(crop_id), dict.fromkeys(COUNT_NAMES, 0))[name] += 1

    for event in events:
        name = EVENT_COUNTS.get(event["event_type"])
        if name:
            add(event.get("crop_id"), name)
        elif event["event_type"] == usage.SEARCH_NO_RESULTS and event.get("search_text"):
            searches[event["search_text"]] = searches.get(event["search_text"], 0) + 1
    for name, rows in (("saved_now", saved_now), ("my_crops_now", my_crops_now)):
        for row in rows:
            if location is None or row.get("psgc_code") == location:
                add(row["crop_id"], name)

    if location is not None:
        farmers = {location: farmers.get(location, 0)}
        subscribers = {location: subscribers.get(location, 0)}
    return {
        "crop_totals": {"summary": summary, "crops": per_crop,
                        "period_events": sum(v for k, v in summary.items() if k not in NOW_COUNTS) + sum(searches.values())},
        "no_result_searches": searches,
        "farmers_per_location": farmers,
        "subscribers_per_location": subscribers,
        "updated_at": datetime.now(timezone.utc).isoformat(),
    }


def for_display(row: dict, crop_names: dict[int, dict], place_names: dict[str, str]) -> dict:
    """A saved row as the Statistics page shows it, with hideSmallCounts() applied everywhere."""
    totals = row.get("crop_totals") or {}
    summary: dict[str, int] = {**dict.fromkeys(COUNT_NAMES, 0), **(totals.get("summary") or {})}
    per_crop: dict[str, dict[str, int]] = totals.get("crops") or {}
    searches: dict[str, int] = row.get("no_result_searches") or {}
    has_data = (totals.get("period_events") or 0) > 0  # "Is there data for the period?"

    def crop_label(crop_id: str) -> dict:
        names = crop_names.get(int(crop_id), {})
        english = names.get("name_english", "Deleted crop")
        return {"crop_id": int(crop_id), "name_english": english, "name_cebuano": names.get("name_cebuano") or english}

    def top(count_name: str) -> list[dict]:
        ranked = sorted(((cid, c.get(count_name, 0)) for cid, c in per_crop.items() if c.get(count_name, 0) > 0),
                        key=lambda item: (-item[1], item[0]))[:TOP_CROPS]
        return [{**crop_label(cid), "count": hide_small_count(count)} for cid, count in ranked]

    farmers = row.get("farmers_per_location") or {}
    subscribers = row.get("subscribers_per_location") or {}
    places = sorted(set(farmers) | set(subscribers), key=lambda code: place_names.get(code, code))
    return {
        "period": row.get("period"),
        "psgc_code": row.get("location_filter"),
        "updated_at": row.get("updated_at"),
        "has_data": has_data,
        "message": None if has_data else NO_DATA,
        "summary": {name: hide_small_count(summary[name]) for name in COUNT_NAMES},
        "most_viewed": top("views"),
        "most_planted": top("planted"),
        "not_found": [{"search_text": text, "count": hide_small_count(count)}
                      for text, count in sorted(searches.items(), key=lambda item: (-item[1], item[0]))[:NOT_FOUND_LIST]],
        "locations": [{"psgc_code": code, "city_municipality": place_names.get(code, code),
                       "farmers": hide_small_count(farmers.get(code, 0)),
                       "sms_subscribers": hide_small_count(subscribers.get(code, 0))} for code in places],
        "crops": [{**crop_label(cid), **{name: hide_small_count(counts.get(name, 0)) for name in COUNT_NAMES}}
                  for cid, counts in sorted(per_crop.items(), key=lambda item: (-item[1].get("views", 0), item[0]))],
    }


# ---------------------------------------------------------------------------
# updateDailyTotals() (Scheduler, 6:00 AM)
# ---------------------------------------------------------------------------

def _shared_counts() -> dict:
    return {
        "saved_now": saved_crops.crop_places(),
        "my_crops_now": my_crops.crop_places(),
        "farmers": users.count_by_location(),
        "subscribers": sms_subscriptions.active_count_by_location(),
    }


def update_daily_totals(today: date) -> int:
    """Total every period for all of Cebu and each city/municipality. Returns how many rows were saved."""
    events = usage_events.since(None)
    shared = _shared_counts()
    places: list[str | None] = [None, *(place["psgc_code"] for place in locations.all_locations())]
    saved = 0
    for period in PERIODS.values():
        recent = in_period(events, period_start(period, today), None)
        for place in places:
            usage_statistics.replace(period, place, compute_daily_totals(in_period(recent, None, place), **shared, location=place))
            saved += 1
    return saved


def current_totals(period: str, place: str | None) -> dict:
    """Up-to-date totals (team decision 9 Dec 2026, docs/changes-from-labs.md C34): added up again each
    time the Statistics page or a report is opened, so a crop planted or harvested a minute ago is
    counted. The result is also saved in usage_statistics, like the daily run does."""
    events = in_period(usage_events.since(period_start(period, clock.today())), None, place)
    row = compute_daily_totals(events, **_shared_counts(), location=place)
    usage_statistics.replace(period, place, row)
    return {**row, "period": period, "location_filter": place}


# ---------------------------------------------------------------------------
# Routes (Active admins and the Master Admin)
# ---------------------------------------------------------------------------

def statistics_for(period: PeriodKey, psgc_code: str | None) -> dict:
    """viewStatistics(period) + filterByLocation(psgcCode)."""
    if psgc_code is not None and not locations.exists(psgc_code):
        raise HTTPException(status_code=404, detail={"code": "location_not_found", "message": "This place is not in SAKA."})
    crop_names = {crop["crop_id"]: crop for crop in crops.names()}
    place_names = {place["psgc_code"]: place["city_municipality"] for place in locations.all_locations()}
    return for_display(current_totals(PERIODS[period], psgc_code), crop_names, place_names)


@router.get("")
def view_statistics(period: PeriodKey = "month", psgc_code: str | None = None,
                    user: CurrentUser = Depends(require(ADMIN, MASTER_ADMIN))):
    """The Statistics page: totals for a period, for all of Cebu or one city/municipality."""
    stats = statistics_for(period, psgc_code)
    stats["places"] = [{"psgc_code": p["psgc_code"], "city_municipality": p["city_municipality"]}
                       for p in locations.all_locations()]
    return stats


@router.get("/crops/{crop_id}")
def crop_details(crop_id: int, period: PeriodKey = "month", psgc_code: str | None = None,
                 user: CurrentUser = Depends(require(ADMIN, MASTER_ADMIN))):
    """getCropDetails(cropId): one crop's totals for the chosen period and place."""
    stats = statistics_for(period, psgc_code)
    found = next((crop for crop in stats["crops"] if crop["crop_id"] == crop_id), None)
    if found is None:
        crop = crops.get(crop_id)
        if crop is None:
            raise HTTPException(status_code=404, detail={"code": "crop_not_found", "message": "This crop is not in the database."})
        found = {"crop_id": crop_id, "name_english": crop["name_english"],
                 "name_cebuano": crop.get("name_cebuano") or crop["name_english"], **dict.fromkeys(COUNT_NAMES, 0)}
    return {"period": stats["period"], "psgc_code": psgc_code, "updated_at": stats["updated_at"], "crop": found}


# --- Download report --------------------------------------------------------

class ReportRequest(BaseModel):
    period: PeriodKey = "month"
    psgc_code: str | None = None
    file_format: Literal["PDF", "CSV"]


# One-time download links: token -> (what to export, who asked, until when). Kept in memory only.
_report_links: dict[str, dict] = {}


def _manila_label(moment: datetime) -> str:
    return moment.astimezone(clock.MANILA).strftime("%B %d, %Y %I:%M %p").replace(" 0", " ")


def build_report(period: PeriodKey, psgc_code: str | None, file_format: str, generated_by: str) -> tuple[bytes, str, str]:
    """Creating Report -> Exporting PDF / Exporting CSV. Returns (file bytes, media type, file name)."""
    stats = statistics_for(period, psgc_code)
    place = next((p["city_municipality"] for p in stats["locations"] if p["psgc_code"] == psgc_code), psgc_code)
    report = {
        "period_label": PERIODS[period].capitalize(),
        "place_label": place or "All of Cebu",
        "updated_label": _manila_label(datetime.fromisoformat(stats["updated_at"])) if stats["updated_at"] else "-",
        "generated_by": generated_by,
        "generated_label": _manila_label(clock.now()),
    }
    name = f"saka-statistics-{period}{'-' + psgc_code if psgc_code else ''}-{clock.today().isoformat()}"
    if file_format == "PDF":
        return reports.export_pdf(stats, report), "application/pdf", f"{name}.pdf"
    return reports.export_csv(stats, report), "text/csv; charset=utf-8", f"{name}.csv"


@router.post("/report")
def request_report(body: ReportRequest, user: CurrentUser = Depends(require(ADMIN, MASTER_ADMIN))):
    """The user taps "Download report" and picks PDF or CSV: returns a link the phone's browser opens
    (one use, 5 minutes), so the file downloads without a login header."""
    if body.psgc_code is not None and not locations.exists(body.psgc_code):
        raise HTTPException(status_code=404, detail={"code": "location_not_found", "message": "This place is not in SAKA."})
    role = "Master Admin" if user.role == MASTER_ADMIN else "Admin"
    now = time.time()
    for token in [t for t, link in _report_links.items() if link["expires"] < now]:
        del _report_links[token]
    token = secrets.token_urlsafe(24)
    _report_links[token] = {
        "period": body.period, "psgc_code": body.psgc_code, "file_format": body.file_format,
        "generated_by": f"{users.display_name(user.user_id)} ({role})", "expires": now + REPORT_LINK_SECONDS,
    }
    return {"path": f"/statistics/report/{token}", "expires_in_seconds": REPORT_LINK_SECONDS}


@router.get("/report/{token}")
def download_report(token: str):
    link = _report_links.pop(token, None)
    if link is None or link["expires"] < time.time():
        raise HTTPException(status_code=404, detail={"code": "report_link_expired",
                                                     "message": "This download link has expired. Please tap Download report again."})
    content, media_type, filename = build_report(link["period"], link["psgc_code"], link["file_format"], link["generated_by"])
    return Response(content=content, media_type=media_type,
                    headers={"Content-Disposition": f'attachment; filename="{filename}"'})
