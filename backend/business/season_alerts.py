"""Alerts and Notifications Subsystem: Seasonal Planting Alerts Function (UC11, Lucid page 47).

Part of the 6:00 AM daily run (business/daily_jobs.py). On the 1st of a month, the crops whose
planting_season_start is that month (visible crops only) are announced in every location where a
farmer or admin lives, with advice from that location's 7-day forecast (Weather Rule Engine):
  Clear   -> "Good time to plant"
  Caution -> "Plant with care"
  Storm   -> "Wait before planting"
Several crops make one alert per user. Only users with planting_season_updates on (notify() checks).
Each location's alert is recorded in season_alerts, so a second run on the same day sends nothing.
If Open-Meteo fails, the last saved forecast is used (Weather Data Service).
Push messages are English for now. SMS copies (UC10, up to three crops, in the subscriber's language)
go to subscribers who chose planting season updates (business/sms_alerts.py).
"""

import logging
from datetime import date

from business import sms_alerts
from business.notifications import notify
from business.weather_recommendation import DEFAULT_PLANTING_DAYS, thresholds, window_days
from data import crops, locations, season_alerts, users
from services import weather_data, weather_rules

log = logging.getLogger("saka.season")

SETTING = "planting_season_updates"
CROPS_SCREEN = "/farmer/crops"

ADVICE = {
    weather_rules.CLEAR: "Good time to plant: the next 7 days look clear.",
    weather_rules.CAUTION: "Plant with care: strong wind or heavy rain is possible in the next 7 days.",
    weather_rules.STORM: "Wait before planting: a storm is forecast in the next 7 days.",
}


def crop_list(names: list[str]) -> str:
    """["Okra"] -> "Okra"; ["Okra", "Pechay", "Mustard"] -> "Okra, Pechay and Mustard"."""
    if len(names) == 1:
        return names[0]
    return f"{', '.join(names[:-1])} and {names[-1]}"


def season_message(crop_names: list[str], level: str) -> str:
    return f"Planting season starts for {crop_list(crop_names)}. {ADVICE[level]}"


def open_target(starting: list[dict]) -> str:
    """One crop opens its details; several open the crop list."""
    return f"{CROPS_SCREEN}/{starting[0]['crop_id']}" if len(starting) == 1 else CROPS_SCREEN


def send_season_alerts(today: date) -> int:
    """Daily season check. Returns how many notifications were sent."""
    if today.day != 1:
        return 0
    starting = crops.season_starts_in(today.month)
    if not starting:
        return 0  # no crop's planting season starts today: nothing is sent

    names = [crop["name_english"] for crop in starting]
    limits = thresholds()
    days = window_days("planting_window_days", DEFAULT_PLANTING_DAYS)
    sent = 0
    for location in locations.get_many(users.farm_locations_in_use()):
        psgc_code = location["psgc_code"]
        if season_alerts.sent_on(psgc_code, today):
            continue
        try:
            forecast = weather_data.get_forecast(psgc_code)
        except weather_data.ForecastUnavailable:
            log.warning("No forecast for %s: season alert not sent", psgc_code)
            continue
        week = forecast.next_days(today, days)
        level = weather_rules.weather_level(week["wind"], week["rain"], limits)
        alert = season_alerts.add(
            {
                "psgc_code": psgc_code,
                "crops": [crop["crop_id"] for crop in starting],
                "advice_level": level,
                "sent_date": today.isoformat(),
            }
        )
        user_ids = users.ids_in_location(psgc_code)
        for user_id in user_ids:
            saved = notify(
                user_id,
                notification_type="season alert",
                setting=SETTING,
                title="Planting season starts",
                message=season_message(names, level),
                open_target=open_target(starting),
                source_type="season_alerts",
                source_id=alert["alert_id"],
            )
            sent += 1 if saved else 0
        sms_alerts.season_copies(starting, level, user_ids)
    return sent
