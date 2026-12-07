"""Weather-Based Planning Subsystem: AI Planning Assistant Function (UC8, Lucid page 44, wireframe wf_06).

The farmer asks for a simple planting plan for a crop. The plan:
  1. gets the 7-day forecast for the farmer's location (Weather Data Service; the last saved forecast
     if Open-Meteo fails, and the screen shows its date),
  2. sends best_season, days_to_harvest and the forecast to the AI (AI Planning Connector),
  3. computes expected_harvest_date = planting date + days_to_harvest (same math as My Crops),
  4. replaces the farmer's old plan for this crop ("Generate New Plan"), saves the new one,
  5. records an anonymous "planting plan" usage event.
Plans are always in English for now (CLAUDE.md: plan_language = 'English').
AI failure -> "Plan could not be generated. Please try again."
"""

import json
from datetime import date, timedelta

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from access import FARMER, CurrentUser, require
from business import usage
from business.weather_recommendation import DEFAULT_PLANTING_DAYS, forecast_for, thresholds, window_days
from data import crops, planting_plans, usage_events
from services import ai_planning_connector, clock, weather_data, weather_rules

router = APIRouter(prefix="/plans", tags=["ai planning"])

PLAN_FAILED = "Plan could not be generated. Please try again."
PLAN_LANGUAGE = "English"


class PlanRequest(BaseModel):
    crop_id: int


def daily_forecast(forecast: weather_data.Forecast, today: date, days: int) -> list[dict]:
    """The hourly forecast turned into one line per day, which is easier for the AI to read."""
    result = []
    for offset in range(days):
        day = today + timedelta(days=offset)
        hours = forecast.next_days(day, 1)
        if not hours["temperature"]:
            break  # an old (last saved) forecast may not reach this far
        result.append(
            {
                "date": day.isoformat(),
                "temp_min": round(min(hours["temperature"])),
                "temp_max": round(max(hours["temperature"])),
                "rain_total": round(sum(hours["rain"]), 1),
                "wind_max": round(max(hours["wind"])),
            }
        )
    return result


def plan_view(row: dict, outdated: bool | None = None) -> dict:
    """A saved plan as the app shows it."""
    content = json.loads(row["plan_text"])
    names = row.get("crops") or {}
    view = {
        "plan_id": row["plan_id"],
        "crop_id": row["crop_id"],
        "name_english": names.get("name_english"),
        "name_cebuano": names.get("name_cebuano"),
        "summary": content["summary"],
        "planting_date": content["planting_date"],
        "steps": content["steps"],
        "expected_harvest_date": row["expected_harvest_date"],
        "forecast_date": row["forecast_date"],
        "created_at": row["created_at"],
        "plan_language": PLAN_LANGUAGE,
    }
    if outdated is not None:
        view["outdated"] = outdated  # only known right after generating
    return view


def visible_crop_or_404(crop_id: int) -> dict:
    crop = crops.get(crop_id)
    if crop is None or crop["is_hidden"]:
        raise HTTPException(status_code=404, detail={"code": "crop_not_found", "message": "This crop is not available right now."})
    return crop


@router.post("")
def generate_plan(body: PlanRequest, user: CurrentUser = Depends(require(FARMER))):
    """generatePlan(): "Generate Planting Plan" on crop details, or "New plan for new weather"."""
    crop = visible_crop_or_404(body.crop_id)
    forecast = forecast_for(user)
    today = clock.today()
    window = window_days("planting_window_days", DEFAULT_PLANTING_DAYS)
    week = forecast.next_days(today, window)
    level = weather_rules.weather_level(week["wind"], week["rain"], thresholds())

    try:
        content = ai_planning_connector.generate_plan(crop, today, daily_forecast(forecast, today, window), level)
    except ai_planning_connector.AiUnavailable:
        raise HTTPException(status_code=503, detail={"code": "plan_failed", "message": PLAN_FAILED})

    planting_date = date.fromisoformat(content["planting_date"])
    expected_harvest = planting_date + timedelta(days=int(crop["days_to_harvest"]))
    planting_plans.delete_for_crop(user.user_id, crop["crop_id"])
    row = planting_plans.add(
        {
            "user_id": user.user_id,
            "crop_id": crop["crop_id"],
            "plan_text": json.dumps(content),
            "expected_harvest_date": expected_harvest.isoformat(),
            "forecast_date": forecast.retrieved_at.isoformat(),
        }
    )
    usage_events.add(event_type=usage.PLANTING_PLAN, crop_id=crop["crop_id"], psgc_code=user.psgc_code, search_text=None)
    row = {**row, "crops": {"name_english": crop["name_english"], "name_cebuano": crop["name_cebuano"]}}
    return plan_view(row, outdated=forecast.outdated)


@router.get("")
def list_plans(user: CurrentUser = Depends(require(FARMER))):
    """The AI Planner page: the farmer's saved plans, newest first (empty -> "No saved plans yet.")."""
    return [plan_view(row) for row in planting_plans.for_user(user.user_id)]


@router.get("/{plan_id}")
def view_plan(plan_id: int, user: CurrentUser = Depends(require(FARMER))):
    """viewPlan(): one saved plan (only the farmer's own)."""
    row = planting_plans.get(plan_id)
    if row is None or row["user_id"] != user.user_id:
        raise HTTPException(status_code=404, detail={"code": "plan_not_found", "message": "This plan was not found."})
    return plan_view(row)
