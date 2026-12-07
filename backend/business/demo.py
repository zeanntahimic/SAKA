"""Demo mode for the showcase (admins only, and only when DEMO_MODE=true in backend/.env).

Not in the labs: a tool to show the alerts without waiting for real weather or the calendar.
  * Simulate weather: an admin picks a location and a scenario (typhoon, heavy rain, clear). A made-up
    7-day forecast is given to the real Weather Rule Engine (storm_alerts.apply_rules), which then
    sends storm alerts, advisories or the all-clear (UC12) by push and SMS exactly as for real weather.
    The scenario's numbers are taken from the thresholds in app_config, so it reaches them; the
    thresholds and the rules are not changed. While simulated, Home and Check Planting / Check Harvest
    for that location use the simulated forecast too (UC9).
  * Send seasonal notification now: the planting season alert (UC11) for the crops whose planting
    season starts in a chosen month, right away.
  * Reset demo: forget the simulated forecasts and the demo storm levels: back to Open-Meteo.

Safety: every demo push and SMS starts with "[DEMO]" and goes only to test users (their
sms_subscriptions row has is_test = true). Demo runs keep their own storm level per location and
write no storm_alerts / season_alerts rows, so the real alerts, the real location levels and the real
6:00 AM season check are not affected. Demo state is kept in memory: restarting the backend resets it.
When DEMO_MODE is not true these routes do not exist (404) and nothing here can run.
"""

import logging
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

import config
from access import ADMIN, MASTER_ADMIN, CurrentUser, require
from business import season_alerts, storm_alerts
from business.weather_recommendation import thresholds
from data import crops, locations, sms_subscriptions, users
from services import clock, weather_data, weather_rules

log = logging.getLogger("saka.demo")

TYPHOON, HEAVY_RAIN, CLEAR_SKY = "typhoon", "heavy_rain", "clear"
SCENARIOS = (TYPHOON, HEAVY_RAIN, CLEAR_SKY)
STORM_STARTS_IN_HOURS = 6   # the simulated storm begins 6 hours from now (inside the 3-day look-ahead)
CALM_WIND, WARM = 10.0, 28.0

_levels: dict[str, str] = {}      # demo storm level per location (Clear / Storm), separate from the real one
_scenarios: dict[str, str] = {}   # which scenario each location is simulating


def demo_on() -> None:
    """Every demo route: 404 when demo mode is off, as if it did not exist."""
    if not config.DEMO_MODE:
        raise HTTPException(status_code=404, detail="Not Found")


router = APIRouter(prefix="/demo", tags=["demo"], dependencies=[Depends(demo_on)])
demo_admin = require(ADMIN, MASTER_ADMIN)


def scenario_forecast(psgc_code: str, scenario: str, now: datetime, limits: weather_rules.Thresholds) -> weather_data.Forecast:
    """A 7-day hourly forecast starting at midnight today (like Open-Meteo's), with the scenario's weather.
    typhoon:    wind and rain above the storm thresholds for 12 hours
    heavy_rain: rain above the storm threshold for 4 hours, light wind
    clear:      light wind, no rain (below the all-clear limits)"""
    hours = weather_data.FORECAST_DAYS * 24
    wind, rain, temperature = [CALM_WIND] * hours, [0.0] * hours, [WARM] * hours
    start = now.hour + STORM_STARTS_IN_HOURS
    if scenario == TYPHOON:
        for hour in range(start, start + 12):
            wind[hour] = limits.storm_wind + 18
            rain[hour] = limits.storm_rain + 5
    elif scenario == HEAVY_RAIN:
        for hour in range(start, start + max(4, limits.storm_rain_hours)):
            rain[hour] = limits.storm_rain + 5
    return weather_data.Forecast(
        psgc_code=psgc_code,
        retrieved_at=now,
        hourly_wind=wind,
        hourly_rain=rain,
        hourly_temperature=temperature,
        simulated=True,
    )


def test_users_by_location() -> dict[str, list[str]]:
    """Test users (is_test subscriptions), grouped by their account's location."""
    grouped: dict[str, list[str]] = {}
    for user_id in sms_subscriptions.test_user_ids():
        psgc_code = (users.get(user_id) or {}).get("psgc_code")
        if psgc_code:
            grouped.setdefault(psgc_code, []).append(user_id)
    return grouped


def place_name(location: dict) -> str:
    return f"{location['city_municipality']}, {location['province']}"


# --- Routes ---------------------------------------------------------------------------------------------


@router.get("/status")
def demo_status(admin: CurrentUser = Depends(demo_admin)):
    """What the demo screen shows: locations to choose from, test users, and what is simulated now."""
    test_users = test_users_by_location()
    rows = locations.get_many(users.farm_locations_in_use() + list(test_users))
    return {
        "scenarios": list(SCENARIOS),
        "locations": [
            {"psgc_code": row["psgc_code"], "name": place_name(row), "test_users": len(test_users.get(row["psgc_code"], []))}
            for row in sorted(rows, key=place_name)
        ],
        "simulations": [
            {"psgc_code": code, "scenario": scenario, "level": _levels.get(code, weather_rules.CLEAR)}
            for code, scenario in _scenarios.items()
        ],
        "test_users": sum(len(ids) for ids in test_users.values()),
    }


class SimulateRequest(BaseModel):
    psgc_code: str = Field(min_length=1, max_length=20)
    scenario: str = Field(pattern="^(typhoon|heavy_rain|clear)$")


@router.post("/weather")
def simulate_weather(body: SimulateRequest, admin: CurrentUser = Depends(demo_admin)):
    """Simulate the weather of one location, then run the storm check on it right away."""
    location = locations.get(body.psgc_code)
    if location is None:
        raise HTTPException(status_code=400, detail={"code": "invalid_location", "message": "Please choose a location."})
    now = clock.now()
    limits = thresholds()
    forecast = scenario_forecast(body.psgc_code, body.scenario, now, limits)
    weather_data.simulate(forecast)
    _scenarios[body.psgc_code] = body.scenario

    test_ids = test_users_by_location().get(body.psgc_code, [])
    level = _levels.get(body.psgc_code, weather_rules.CLEAR)
    clear_wind, clear_rain = storm_alerts.clear_limits()
    result = storm_alerts.apply_rules(location, level, forecast, now, limits, clear_wind, clear_rain, demo_user_ids=test_ids)
    if result.startswith("storm alert"):
        _levels[body.psgc_code] = weather_rules.STORM
    elif result.startswith("all-clear"):
        _levels[body.psgc_code] = weather_rules.CLEAR
    log.info("Demo weather %s in %s by %s: %s", body.scenario, body.psgc_code, admin.user_id, result)
    return {
        "result": result,
        "level": _levels.get(body.psgc_code, weather_rules.CLEAR),
        "test_users": len(test_ids),
        "explanation": explain(result, len(test_ids)),
    }


def explain(result: str, test_users: int) -> str:
    """One plain sentence for the admin."""
    if result.startswith("storm alert"):
        text = "Storm thresholds reached: storm alerts and advisories were sent."
    elif result.startswith("all-clear"):
        text = "The weather is back below the all-clear limits: an all-clear was sent."
    elif result == "storm continues":
        text = "A storm alert is already active here, so nothing new was sent (the same as real weather). Simulate clear weather to send the all-clear."
    else:
        text = "No storm in the next 3 days: nothing was sent."
    if test_users == 0:
        text += " No test users live in this location, so nobody got it."
    return text


class SeasonRequest(BaseModel):
    month: int = Field(ge=1, le=12)


@router.post("/season")
def send_season_now(body: SeasonRequest, admin: CurrentUser = Depends(demo_admin)):
    """The planting season alert for the crops whose planting season starts in this month, sent now."""
    starting = crops.season_starts_in(body.month)
    if not starting:
        return {"sent": 0, "crops": [], "explanation": "No crop's planting season starts in this month: nothing was sent."}
    today = clock.today()
    sent = 0
    for psgc_code, test_ids in test_users_by_location().items():
        sent += season_alerts.send_for_location(psgc_code, starting, today, demo_user_ids=test_ids)
    names = [crop["name_english"] for crop in starting]
    log.info("Demo season alert for month %s by %s: %s sent", body.month, admin.user_id, sent)
    explanation = f"Planting season alert for {', '.join(names)} sent to {sent} test user(s)."
    if sent == 0:
        explanation += " No test users got it (none marked is_test, or their planting season updates are off)."
    return {"sent": sent, "crops": names, "explanation": explanation}


@router.post("/reset")
def reset_demo(admin: CurrentUser = Depends(demo_admin)):
    """Forget every simulated forecast and demo storm level: back to the real Open-Meteo forecasts."""
    weather_data.clear_simulations()
    _levels.clear()
    _scenarios.clear()
    log.info("Demo reset by %s", admin.user_id)
    return {"explanation": "Demo reset: every location uses the real Open-Meteo forecast again."}
