"""Alerts and Notifications Subsystem: Storm Alerts Function (UC12 Weather Recommendation Alert, Lucid page 48).

Run by the Scheduler every hour (services/scheduler.py). A location is checked every 3 hours,
or every hour while its storm alert is active (CLAUDE.md "Forecasts"). Only locations where a
farmer or admin lives are checked.

For each location (Lucid "Location" states: Clear <-> Storm Alert Active):
  * Clear, and the next 3 days reach the storm thresholds (wind >= 62 km/h, or rain >= 15 mm/h
    for 2 hours) -> Storm:
      - users with crops in My Crops get a storm alert with advice per crop:
        "harvest early if mature" (85% or more of the harvest time passed) or "protect your crop";
      - users without planted crops get a storm advisory: planting is not recommended for now.
  * Storm, and every hour of the next 3 days is below wind 39 km/h and rain 7.5 mm/h -> Clear:
    everyone gets an all-clear.
  * Anything else: nothing new is sent (SAKA's location levels are only Clear and Storm,
    so a location already alerted is not alerted again until it has been cleared).
Sent right away at any hour, only to users with weather_alerts on (notify() checks the setting).
If Open-Meteo fails, the last saved forecast is used (Weather Data Service).
Push messages are English for now. SMS copies (UC10) go to subscribers who chose weather alerts,
in their language (business/sms_alerts.py).
"""

import logging
from datetime import date, datetime, timedelta

from business import sms_alerts
from business.notifications import notify
from business.weather_recommendation import crop_storm_advice, thresholds
from data import app_config, locations, my_crops, storm_alerts, users
from services import clock, weather_data, weather_rules

log = logging.getLogger("saka.storm")

CLEAR, STORM = weather_rules.CLEAR, weather_rules.STORM
LOOK_AHEAD_DAYS = 3        # CLAUDE.md: "next 3 days reach wind >= 62 km/h ..."
CHECK_EVERY_HOURS = 3      # every 3 hours; every hour while a storm alert is active
SETTING = "weather_alerts"
MY_CROPS_SCREEN = "/farmer/my-crops"
HOME_SCREEN = "/farmer/home"

# What each kind of message is called in `notifications` (the Alerts screen files them under "Weather").
STORM_ALERT, ADVISORY, ALL_CLEAR = "storm alert", "storm advisory", "all-clear"


def is_due(level: str, hour: int) -> bool:
    """Every hour while the location has a storm alert, otherwise every 3 hours (0:00, 3:00, 6:00, ...)."""
    return level == STORM or hour % CHECK_EVERY_HOURS == 0


def when_text(storm_time: datetime, now: datetime) -> str:
    """"today", "tomorrow" or "on Sat, Dec 12"."""
    days = (storm_time.date() - now.date()).days
    if days <= 0:
        return "today"
    if days == 1:
        return "tomorrow"
    return f"on {storm_time.strftime('%a')}, {storm_time.strftime('%b')} {storm_time.day}"


def cause_text(wind: list[float], rain: list[float], limits: weather_rules.Thresholds) -> str:
    """Which storm threshold was reached: strong winds, heavy rain, or both."""
    windy = any(value >= limits.storm_wind for value in wind)
    rainy = weather_rules.rain_run(rain, limits.storm_rain, limits.storm_rain_hours) is not None
    if windy and rainy:
        return "Strong winds and heavy rain"
    return "Strong winds" if windy else "Heavy rain"


def crop_name(entry: dict) -> str:
    return (entry.get("crops") or {}).get("name_english") or "Your crop"


def crop_advice_lines(entries: list[dict], today: date) -> str:
    """"Pechay: harvest early if mature. Okra: protect your crop." The same crop with the same advice is named once."""
    lines: list[str] = []
    for entry in entries:
        advice = crop_storm_advice(entry, today)
        line = f"{crop_name(entry)}: {advice[0].lower()}{advice[1:]}."
        if line not in lines:
            lines.append(line)
    return " ".join(lines)


def storm_alert_message(place: str, cause: str, when: str, entries: list[dict], today: date) -> str:
    return f"Storm alert in {place}. {cause} expected {when}. {crop_advice_lines(entries, today)}"


def advisory_message(place: str, cause: str, when: str) -> str:
    return f"Storm expected in {place}. {cause} expected {when}. Planting is not recommended for now."


def all_clear_message(place: str) -> str:
    return f"The weather in {place} is back to normal."


def clear_limits() -> tuple[float, float]:
    values = app_config.get_numbers(["clear_wind", "clear_rain"])
    if values["clear_wind"] is None or values["clear_rain"] is None:
        raise RuntimeError("app_config is missing clear_wind or clear_rain")
    return values["clear_wind"], values["clear_rain"]


def send_storm_alerts(location: dict, hours: dict, storm_hour: int, limits, now: datetime) -> dict:
    """Clear -> Storm: per-crop advice to users with planted crops, an advisory to everyone else."""
    psgc_code, place = location["psgc_code"], location["city_municipality"]
    when = when_text(now.replace(minute=0, second=0, microsecond=0) + timedelta(hours=storm_hour), now)
    cause = cause_text(hours["wind"], hours["rain"], limits)
    user_ids = users.ids_in_location(psgc_code)
    entries_by_user: dict[str, list[dict]] = {}
    for entry in my_crops.for_users(user_ids):
        entries_by_user.setdefault(entry["user_id"], []).append(entry)

    sent = {"storm_alerts": 0, "advisories": 0}
    alert = storm_alerts.add(
        {"psgc_code": psgc_code, "alert_level": STORM, "alert_type": "storm alert", "alerted_at": now.isoformat()}
    )
    advisory = None
    for user_id in user_ids:
        entries = entries_by_user.get(user_id)
        if entries:
            saved = notify(
                user_id,
                notification_type=STORM_ALERT,
                setting=SETTING,
                title="Storm alert",
                message=storm_alert_message(place, cause, when, entries, now.date()),
                open_target=MY_CROPS_SCREEN,
                source_type="storm_alerts",
                source_id=alert["alert_id"],
            )
            sent["storm_alerts"] += 1 if saved else 0
        else:
            if advisory is None:
                advisory = storm_alerts.add(
                    {"psgc_code": psgc_code, "alert_level": STORM, "alert_type": "advisory", "alerted_at": now.isoformat()}
                )
            saved = notify(
                user_id,
                notification_type=ADVISORY,
                setting=SETTING,
                title="Storm advisory",
                message=advisory_message(place, cause, when),
                open_target=HOME_SCREEN,
                source_type="storm_alerts",
                source_id=advisory["alert_id"],
            )
            sent["advisories"] += 1 if saved else 0
    # SMS copies: per-crop advice to users with planted crops, the advisory to everyone else.
    today = now.date()
    sms_alerts.storm_alert_copies(
        place,
        {user_id: [(entry.get("crops") or {}, crop_storm_advice(entry, today)) for entry in entries]
         for user_id, entries in entries_by_user.items() if user_id in user_ids},
    )
    sms_alerts.storm_advisory_copies(place, [user_id for user_id in user_ids if user_id not in entries_by_user])
    locations.set_storm_alert_level(psgc_code, STORM)
    return sent


def send_all_clear(location: dict, now: datetime) -> int:
    """Storm -> Clear: everyone in the location hears that the weather is back to normal."""
    psgc_code = location["psgc_code"]
    alert = storm_alerts.add(
        {"psgc_code": psgc_code, "alert_level": CLEAR, "alert_type": "all-clear", "alerted_at": now.isoformat()}
    )
    sent = 0
    user_ids = users.ids_in_location(psgc_code)
    for user_id in user_ids:
        saved = notify(
            user_id,
            notification_type=ALL_CLEAR,
            setting=SETTING,
            title="All clear",
            message=all_clear_message(location["city_municipality"]),
            open_target=HOME_SCREEN,
            source_type="storm_alerts",
            source_id=alert["alert_id"],
        )
        sent += 1 if saved else 0
    sms_alerts.all_clear_copies(location["city_municipality"], user_ids)
    locations.set_storm_alert_level(psgc_code, CLEAR)
    return sent


def check_location(location: dict, now: datetime, limits, clear_wind: float, clear_rain: float) -> str:
    """Check one location's next 3 days and send what is needed. Returns what happened, for the log."""
    level = location.get("storm_alert_level") or CLEAR
    try:
        # Always a new forecast here: this check is what keeps forecasts fresh (every 3 hours, hourly in a storm).
        forecast = weather_data.refresh(location["psgc_code"])
    except weather_data.ForecastUnavailable:
        return "no forecast"
    hours = forecast.next_hours(now, LOOK_AHEAD_DAYS * 24)
    if not hours["wind"]:
        return "forecast too old"

    if level == CLEAR:
        storm_hour = weather_rules.first_storm_hour(hours["wind"], hours["rain"], limits)
        if storm_hour is None:
            return "clear"
        sent = send_storm_alerts(location, hours, storm_hour, limits, now)
        return f"storm alert ({sent['storm_alerts']} alerts, {sent['advisories']} advisories)"

    if weather_rules.is_all_clear(hours["wind"], hours["rain"], clear_wind, clear_rain):
        return f"all-clear ({send_all_clear(location, now)} sent)"
    return "storm continues"


def run_storm_checks(now: datetime | None = None, every_location: bool = False) -> dict:
    """The hourly job. `every_location=True` checks all locations now (for testing by hand)."""
    now = now or clock.now()
    limits = thresholds()
    clear_wind, clear_rain = clear_limits()
    results = {}
    for location in locations.get_many(users.farm_locations_in_use()):
        if not every_location and not is_due(location.get("storm_alert_level") or CLEAR, now.hour):
            continue
        try:
            results[location["city_municipality"]] = check_location(location, now, limits, clear_wind, clear_rain)
        except Exception:  # one location failing must not stop the others
            log.exception("Storm check failed for %s", location["psgc_code"])
            results[location["city_municipality"]] = "error"
    if results:
        log.info("Storm checks at %s: %s", now.strftime("%H:%M"), results)
    return results
