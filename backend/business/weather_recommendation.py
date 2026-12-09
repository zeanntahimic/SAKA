"""Weather-Based Planning Subsystem: Weather-Based Recommendation Function (UC9, Lucid page 45).

"Check Planting" on crop details and "Check Harvest" on a My Crops card. Each check:
  1. gets the forecast for the farmer's location (Weather Data Service, last saved one if Open-Meteo fails),
  2. asks the Weather Rule Engine for the result,
  3. records it in weather_checks and as an anonymous "weather check" usage event,
  4. returns it for the screen.
The push copy of the result (sendResult) is added with the Push Notification Service in UC5,
and the SMS copy with UC10.
"""

from datetime import date, timedelta

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from access import FARMER, CurrentUser, require
from business import sms_alerts, usage
from business.my_crops import early_share, own_entry_or_404
from data import app_config, crops, locations, usage_events, weather_checks
from services import clock, weather_data, weather_rules
from services.weather_rules import Thresholds

router = APIRouter(prefix="/weather", tags=["weather"])

DEFAULT_PLANTING_DAYS = 7  # CLAUDE.md: the planting check uses the 7-day forecast
DEFAULT_HARVEST_DAYS = 3   # team decision 5 Dec 2026: same 3 days as the storm alerts

FORECAST_UNAVAILABLE = "The weather forecast is not available right now. Please try again later."


def thresholds() -> Thresholds:
    values = app_config.get_numbers(
        ["storm_wind", "storm_rain", "storm_rain_hours", "caution_wind", "caution_rain", "caution_rain_hours"]
    )
    missing = [key for key, value in values.items() if value is None]
    if missing:
        raise RuntimeError(f"app_config is missing: {', '.join(missing)}")
    return Thresholds(
        storm_wind=values["storm_wind"],
        storm_rain=values["storm_rain"],
        storm_rain_hours=int(values["storm_rain_hours"]),
        caution_wind=values["caution_wind"],
        caution_rain=values["caution_rain"],
        caution_rain_hours=int(values["caution_rain_hours"]),
    )


def window_days(key: str, default: int) -> int:
    return int(app_config.get_number(key) or default)


def forecast_for(user: CurrentUser) -> weather_data.Forecast:
    if not user.psgc_code:
        raise HTTPException(status_code=400, detail={"code": "no_location", "message": "Please set your farm location first."})
    try:
        return weather_data.get_forecast(user.psgc_code)
    except weather_data.ForecastUnavailable:
        raise HTTPException(status_code=503, detail={"code": "forecast_unavailable", "message": FORECAST_UNAVAILABLE})


def save_check(user: CurrentUser, crop_id: int, check_type: str, result: str, forecast, entry_id: int | None = None):
    weather_checks.add(
        {
            "user_id": user.user_id,
            "crop_id": crop_id,
            "entry_id": entry_id,
            "check_type": check_type,
            "result": result,
            "forecast_date": forecast.retrieved_at.isoformat(),
        }
    )
    usage_events.add(event_type=usage.WEATHER_CHECK, crop_id=crop_id, psgc_code=user.psgc_code, search_text=None)


def forecast_info(forecast: weather_data.Forecast) -> dict:
    """Shown under every result: when the forecast was made, and whether it is the last saved one."""
    return {"forecast_date": forecast.retrieved_at.isoformat(), "outdated": forecast.outdated, "simulated": forecast.simulated}


class PlantingCheckRequest(BaseModel):
    crop_id: int


class HarvestCheckRequest(BaseModel):
    entry_id: int


@router.post("/planting-check")
def planting_check(body: PlantingCheckRequest, user: CurrentUser = Depends(require(FARMER))):
    """The farmer taps "Check Planting" on a crop's details page."""
    crop = crops.get(body.crop_id)
    if crop is None or crop["is_hidden"]:
        raise HTTPException(status_code=404, detail={"code": "crop_not_found", "message": "This crop is not available right now."})
    if not weather_rules.has_ideal_weather_values(crop):
        return {"available": False, "message": weather_rules.NOT_AVAILABLE}

    forecast = forecast_for(user)
    hours = forecast.next_days(clock.today(), window_days("planting_window_days", DEFAULT_PLANTING_DAYS))
    check = weather_rules.check_planting(crop, hours["wind"], hours["rain"], hours["temperature"], thresholds())
    save_check(user, crop["crop_id"], "planting", check["result"], forecast)
    sms_alerts.in_background(sms_alerts.planting_check_copy, user.user_id, crop, check["result"], forecast.simulated)
    return {"available": True, **check, **forecast_info(forecast)}


@router.post("/harvest-check")
def harvest_check(body: HarvestCheckRequest, user: CurrentUser = Depends(require(FARMER))):
    """The farmer taps "Check Harvest" on a crop card in My Crops."""
    entry = own_entry_or_404(body.entry_id, user)
    forecast = forecast_for(user)
    now = clock.now()
    hours = forecast.next_hours(now, window_days("harvest_window_days", DEFAULT_HARVEST_DAYS) * 24)
    storm_hour = weather_rules.first_storm_hour(hours["wind"], hours["rain"], thresholds())

    result = weather_rules.check_harvest(
        now.date(),
        date.fromisoformat(entry["estimated_harvest_date"]),
        date.fromisoformat(entry["early_harvest_start"]),
        storm_forecast=storm_hour is not None,
    )
    save_check(user, entry["crop_id"], "harvest", result, forecast, entry_id=entry["entry_id"])
    crop = entry.get("crops") or crops.get(entry["crop_id"]) or {}
    sms_alerts.in_background(sms_alerts.harvest_check_copy, user.user_id, entry, crop, result, forecast.simulated)

    storm_at = forecast.time_of_hour(now, storm_hour) if storm_hour is not None else None
    return {
        "result": result,
        "storm_expected": storm_at.isoformat() if storm_at else None,
        # During a storm: "Harvest early if mature" (85% or more of the harvest time passed) or "Protect your crop".
        "advice": crop_storm_advice(entry, now.date()) if storm_at else None,
        **forecast_info(forecast),
    }


def crop_storm_advice(entry: dict, today: date) -> str:
    planted = date.fromisoformat(entry["planting_date"])
    harvest = date.fromisoformat(entry["estimated_harvest_date"])
    total = max((harvest - planted).days, 1)
    return weather_rules.crop_advice((today - planted).days / total, early_share())


# ---------------------------------------------------------------------------
# Home screen weather (wireframe wf_02). Not a "weather check": nothing is recorded.
# ---------------------------------------------------------------------------

HOME_FORECAST_DAYS = 4  # the wireframe shows a four-day forecast; the rules still use 7 days (CLAUDE.md section 10)


@router.get("/home")
def home_weather(user: CurrentUser = Depends(require(FARMER))):
    """Weather for the farmer's location: now, the next 4 days (each with a description such as
    "partly_cloudy", C37), the storm level for the next 3 days, and the 7-day level used for the
    "In season this month" advice."""
    forecast = forecast_for(user)
    location = locations.get(user.psgc_code) or {}
    now = clock.now()
    limits = thresholds()

    current = forecast.next_hours(now, 1)
    upcoming = forecast.next_hours(now, window_days("harvest_window_days", DEFAULT_HARVEST_DAYS) * 24)
    storm_hour = weather_rules.first_storm_hour(upcoming["wind"], upcoming["rain"], limits)
    week = forecast.next_days(now.date(), window_days("planting_window_days", DEFAULT_PLANTING_DAYS))

    days = []
    for offset in range(1, HOME_FORECAST_DAYS + 1):
        day = now.date() + timedelta(days=offset)
        hours = forecast.next_days(day, 1)
        if hours["temperature"]:
            days.append(
                {
                    "date": day.isoformat(),
                    "temp_max": round(max(hours["temperature"])),
                    "temp_min": round(min(hours["temperature"])),
                    "rain_total": round(sum(hours["rain"])),
                    "description": weather_data.describe(hours),
                }
            )

    return {
        "location": {"city_municipality": location.get("city_municipality"), "province": location.get("province")},
        "now": {
            "temperature": round(current["temperature"][0]) if current["temperature"] else None,
            "rain": round(current["rain"][0], 1) if current["rain"] else None,
            "wind": round(current["wind"][0]) if current["wind"] else None,
            "description": weather_data.describe(current),
        },
        "days": days,
        "storm_level": weather_rules.weather_level(upcoming["wind"], upcoming["rain"], limits),
        "storm_expected": forecast.time_of_hour(now, storm_hour).isoformat() if storm_hour is not None else None,
        "planting_level": weather_rules.weather_level(week["wind"], week["rain"], limits),
        **forecast_info(forecast),
    }
