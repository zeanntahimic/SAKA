"""Usage Statistics Subsystem: Statistics and Reports Function (UC16, CLAUDE.md "Usage statistics").

What it does:
  * Once a day (6:00 AM run) it totals the anonymous usage_events for each period
    (this week, this month, this year, all time) and each place (all of Cebu, and each
    city/municipality), and saves the totals in usage_statistics.
  * Admins (Active) and the Master Admin read those totals: GET /statistics.
  * They can download them: GET /statistics/report.csv (PDF comes later).
Privacy: only totals, never a name or phone number. Any count from 1 to 4 is shown as
"fewer than 5" (the totals are saved as they are; the rule is applied when they are shown).
"""

import csv
import io
from datetime import date, datetime, timedelta, timezone
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import Response

from access import ADMIN, MASTER_ADMIN, CurrentUser, require
from business import usage
from data import crops, locations, sms_subscriptions, usage_events, usage_statistics, users
from services import clock

router = APIRouter(prefix="/statistics", tags=["UC16 Usage Statistics"])

# Period keys the app sends -> the period names saved in usage_statistics.period
PERIODS = {"week": "this week", "month": "this month", "year": "this year", "all": "all time"}
PeriodKey = Literal["week", "month", "year", "all"]

# usage_events.event_type -> the name of its count
COUNTS = {
    usage.CROP_VIEW: "views",
    usage.SAVE: "saves",
    usage.ADD_TO_MY_CROPS: "my_crops",
    usage.HARVESTED: "harvested",
    usage.REMOVED: "removed",
    usage.AUTO_CLEARED: "auto_cleared",
    usage.WEATHER_CHECK: "weather_checks",
    usage.PLANTING_PLAN: "plans",
}
COUNT_NAMES = list(COUNTS.values())

FEWER_THAN_5 = "fewer than 5"
NO_DATA = "No data for this period yet."
MOST_PLANTED = 5    # how many crops the "Most planted crops" list shows
NOT_FOUND_LIST = 10  # how many "Searched but not found" words are shown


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


def shown(count: int) -> int | str:
    """The privacy rule: 1 to 4 becomes "fewer than 5". 0 and 5 or more are shown as they are."""
    return FEWER_THAN_5 if 0 < count < 5 else count


def total_events(events: list[dict]) -> dict:
    """Count the events: per crop, per count name, and the words searched without results."""
    crop_totals: dict[str, dict[str, int]] = {}
    summary = dict.fromkeys(COUNT_NAMES, 0)
    searches: dict[str, int] = {}
    for event in events:
        name = COUNTS.get(event["event_type"])
        if name:
            summary[name] += 1
            if event.get("crop_id") is not None:  # empty when the crop was deleted
                per_crop = crop_totals.setdefault(str(event["crop_id"]), dict.fromkeys(COUNT_NAMES, 0))
                per_crop[name] += 1
        elif event["event_type"] == usage.SEARCH_NO_RESULTS and event.get("search_text"):
            searches[event["search_text"]] = searches.get(event["search_text"], 0) + 1
    return {"summary": summary, "crop_totals": crop_totals, "no_result_searches": searches}


def in_period(events: list[dict], start: date | None, location: str | None) -> list[dict]:
    """Events from `start` on (None = all time), in one city/municipality (None = all of Cebu)."""
    start_text = start.isoformat() if start else None
    return [
        event for event in events
        if (start_text is None or str(event["event_date"]) >= start_text)
        and (location is None or event.get("psgc_code") == location)
    ]


def totals_row(events: list[dict], farmers: dict[str, int], subscribers: dict[str, int], location: str | None) -> dict:
    """One usage_statistics row (without period and location_filter)."""
    counted = total_events(events)
    if location is not None:
        farmers = {location: farmers.get(location, 0)}
        subscribers = {location: subscribers.get(location, 0)}
    return {
        "crop_totals": {"summary": counted["summary"], "crops": counted["crop_totals"]},
        "no_result_searches": counted["no_result_searches"],
        "farmers_per_location": farmers,
        "subscribers_per_location": subscribers,
        "updated_at": datetime.now(timezone.utc).isoformat(),
    }


def for_display(row: dict, crop_names: dict[int, dict], place_names: dict[str, str]) -> dict:
    """Turn a saved row into what the Statistics screen shows, with the "fewer than 5" rule applied."""
    crop_totals = row.get("crop_totals") or {}
    summary: dict[str, int] = crop_totals.get("summary") or dict.fromkeys(COUNT_NAMES, 0)
    per_crop: dict[str, dict[str, int]] = crop_totals.get("crops") or {}
    searches: dict[str, int] = row.get("no_result_searches") or {}
    has_data = any(summary.values()) or any(searches.values())

    def crop_label(crop_id: str) -> dict:
        names = crop_names.get(int(crop_id), {})
        return {
            "crop_id": int(crop_id),
            "name_english": names.get("name_english", "Deleted crop"),
            "name_cebuano": names.get("name_cebuano", names.get("name_english", "Deleted crop")),
        }

    crops_list = [
        {**crop_label(crop_id), **{name: shown(counts.get(name, 0)) for name in COUNT_NAMES}}
        for crop_id, counts in sorted(per_crop.items(), key=lambda item: (-item[1].get("views", 0), item[0]))
    ]
    planted = sorted(
        ((crop_id, counts.get("my_crops", 0)) for crop_id, counts in per_crop.items() if counts.get("my_crops", 0) > 0),
        key=lambda item: (-item[1], item[0]),
    )[:MOST_PLANTED]
    not_found = sorted(searches.items(), key=lambda item: (-item[1], item[0]))[:NOT_FOUND_LIST]
    farmers = row.get("farmers_per_location") or {}
    subscribers = row.get("subscribers_per_location") or {}
    places = sorted(set(farmers) | set(subscribers), key=lambda code: place_names.get(code, code))

    return {
        "period": row.get("period"),
        "psgc_code": row.get("location_filter"),
        "updated_at": row.get("updated_at"),
        "has_data": has_data,
        "message": None if has_data else NO_DATA,
        "summary": {name: shown(count) for name, count in summary.items()},
        "most_planted": [{**crop_label(crop_id), "count": shown(count)} for crop_id, count in planted],
        "not_found": [{"search_text": text, "count": shown(count)} for text, count in not_found],
        "crops": crops_list,
        "locations": [
            {
                "psgc_code": code,
                "city_municipality": place_names.get(code, code),
                "farmers": shown(farmers.get(code, 0)),
                "sms_subscribers": shown(subscribers.get(code, 0)),
            }
            for code in places
        ],
    }


# ---------------------------------------------------------------------------
# The daily totals (Scheduler, 6:00 AM)
# ---------------------------------------------------------------------------

def update_daily_totals(today: date) -> int:
    """Total every period for all of Cebu and every city/municipality. Returns how many rows were saved."""
    events = usage_events.since(None)
    farmers = users.count_by_location()
    subscribers = sms_subscriptions.active_count_by_location()
    places: list[str | None] = [None, *(place["psgc_code"] for place in locations.all_locations())]
    saved = 0
    for period in PERIODS.values():
        recent = in_period(events, period_start(period, today), None)
        for place in places:
            usage_statistics.replace(period, place, totals_row(in_period(recent, None, place), farmers, subscribers, place))
            saved += 1
    return saved


def saved_or_new(period: str, place: str | None) -> dict:
    """The saved totals; if the daily run has not made them yet (a new place, a new database), make them now."""
    row = usage_statistics.get(period, place)
    if row is None:
        events = in_period(usage_events.since(period_start(period, clock.today())), None, place)
        row = totals_row(events, users.count_by_location(), sms_subscriptions.active_count_by_location(), place)
        usage_statistics.replace(period, place, row)
        row = {**row, "period": period, "location_filter": place}
    return row


# ---------------------------------------------------------------------------
# Routes (Active admins and the Master Admin)
# ---------------------------------------------------------------------------

def statistics_for(period: PeriodKey, psgc_code: str | None) -> dict:
    if psgc_code is not None and not locations.exists(psgc_code):
        raise HTTPException(status_code=404, detail={"code": "location_not_found", "message": "This place is not in SAKA."})
    row = saved_or_new(PERIODS[period], psgc_code)
    crop_names = {crop["crop_id"]: crop for crop in crops.names()}
    place_names = {place["psgc_code"]: place["city_municipality"] for place in locations.all_locations()}
    return for_display(row, crop_names, place_names)


@router.get("")
def view_statistics(
    period: PeriodKey = "month",
    psgc_code: str | None = None,
    user: CurrentUser = Depends(require(ADMIN, MASTER_ADMIN)),
):
    """The Statistics page: totals for a period, for all of Cebu or one city/municipality."""
    stats = statistics_for(period, psgc_code)
    stats["places"] = [
        {"psgc_code": place["psgc_code"], "city_municipality": place["city_municipality"]}
        for place in locations.all_locations()
    ]
    return stats


def report_csv(stats: dict) -> str:
    """The same totals as the screen (same privacy rule), as a CSV file."""
    out = io.StringIO()
    writer = csv.writer(out)
    writer.writerow(["SAKA crop usage statistics"])
    writer.writerow(["Period", stats["period"]])
    writer.writerow(["Place", stats.get("place_name") or "All of Cebu"])
    writer.writerow(["Totals updated", stats["updated_at"]])
    writer.writerow(["Counts from 1 to 4 are shown as \"fewer than 5\" to protect privacy."])
    writer.writerow([])
    if not stats["has_data"]:
        writer.writerow([NO_DATA])
        return out.getvalue()
    writer.writerow(["Totals"])
    writer.writerow(["Crop views", "Saved", "Added to My Crops", "Harvested", "Removed", "Auto-cleared", "Weather checks", "Planting plans"])
    writer.writerow([stats["summary"][name] for name in COUNT_NAMES])
    writer.writerow([])
    writer.writerow(["Per crop"])
    writer.writerow(["Crop (English)", "Crop (Cebuano)", "Crop views", "Saved", "Added to My Crops", "Harvested",
                     "Removed", "Auto-cleared", "Weather checks", "Planting plans"])
    for crop in stats["crops"]:
        writer.writerow([crop["name_english"], crop["name_cebuano"], *(crop[name] for name in COUNT_NAMES)])
    writer.writerow([])
    writer.writerow(["Searched but not found"])
    writer.writerow(["Search", "Times"])
    for search in stats["not_found"]:
        writer.writerow([search["search_text"], search["count"]])
    writer.writerow([])
    writer.writerow(["Users per city/municipality"])
    writer.writerow(["City/municipality", "Farmers and admins", "SMS subscribers"])
    for place in stats["locations"]:
        writer.writerow([place["city_municipality"], place["farmers"], place["sms_subscribers"]])
    return out.getvalue()


@router.get("/report.csv")
def download_csv(
    period: PeriodKey = "month",
    psgc_code: str | None = None,
    user: CurrentUser = Depends(require(ADMIN, MASTER_ADMIN)),
):
    stats = statistics_for(period, psgc_code)
    if psgc_code:
        stats["place_name"] = next((p["city_municipality"] for p in stats["locations"] if p["psgc_code"] == psgc_code), psgc_code)
    filename = f"saka-statistics-{period}{'-' + psgc_code if psgc_code else ''}.csv"
    return Response(
        content=report_csv(stats),
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
