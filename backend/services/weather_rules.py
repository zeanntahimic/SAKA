"""Infrastructure Services: Weather Rule Engine (CLAUDE.md section 5, Lucid page 23).

Fixed rules, no AI. Every function here only does arithmetic on numbers it is given,
so the rules can be tested without a database or the internet.

Levels (thresholds come from app_config):
  Storm   = wind >= storm_wind (62 km/h), or rain >= storm_rain (15 mm/h) for storm_rain_hours (2) hours in a row.
  Caution = wind >= caution_wind (39 km/h), or rain >= caution_rain (7.5 mm/h) for caution_rain_hours (2) hours in a row.
  Clear   = neither.

Planting check (team decision, 5 Dec 2026, "strict" rule), over the next 7 days:
  Not Recommended        = the weather level is Storm.
  Moderately Recommended = the level is Caution, or at least one day is outside the crop's ideal values.
  Recommended            = Clear, and every day is inside the ideal values.
  A day is "ideal" when its average temperature is within ideal_temp_min..ideal_temp_max
  and its total rain is at most max_rainfall (mm per day).

Harvest check (team decision: the storm is looked for in the next 3 days, like the storm alerts):
  Recommended            = the estimated harvest date has arrived.
  Moderately Recommended = in the early-harvest window and a storm is forecast.
  Not Recommended yet    = neither.

Crop advice during a storm: "Harvest early if mature" when 85% or more of the harvest time has passed,
otherwise "Protect your crop" (used by the storm alerts, UC12).
"""

from dataclasses import dataclass
from datetime import date

CLEAR, CAUTION, STORM = "Clear", "Caution", "Storm"

RECOMMENDED = "Recommended"
MODERATELY_RECOMMENDED = "Moderately Recommended"
NOT_RECOMMENDED = "Not Recommended"
NOT_RECOMMENDED_YET = "Not Recommended yet"

NOT_AVAILABLE = "Weather check is not available for this crop."

HARVEST_EARLY = "Harvest early if mature"
PROTECT_CROP = "Protect your crop"


@dataclass(frozen=True)
class Thresholds:
    storm_wind: float
    storm_rain: float
    storm_rain_hours: int
    caution_wind: float
    caution_rain: float
    caution_rain_hours: int


def rain_run(rain: list[float], mm_per_hour: float, hours: int) -> int | None:
    """Index of the first hour where rain reaches `mm_per_hour` for `hours` hours in a row, or None."""
    in_a_row = 0
    for index, value in enumerate(rain):
        in_a_row = in_a_row + 1 if value >= mm_per_hour else 0
        if in_a_row >= hours:
            return index - hours + 1
    return None


def first_hour_at(wind: list[float], rain: list[float], wind_limit: float, rain_limit: float, rain_hours: int) -> int | None:
    """First hour index where the wind or the rain limit is reached, or None."""
    windy = next((index for index, value in enumerate(wind) if value >= wind_limit), None)
    rainy = rain_run(rain, rain_limit, rain_hours)
    found = [index for index in (windy, rainy) if index is not None]
    return min(found) if found else None


def first_storm_hour(wind: list[float], rain: list[float], limits: Thresholds) -> int | None:
    return first_hour_at(wind, rain, limits.storm_wind, limits.storm_rain, limits.storm_rain_hours)


def weather_level(wind: list[float], rain: list[float], limits: Thresholds) -> str:
    """getWeatherLevel(forecast): Clear, Caution or Storm for these hours."""
    if first_storm_hour(wind, rain, limits) is not None:
        return STORM
    if first_hour_at(wind, rain, limits.caution_wind, limits.caution_rain, limits.caution_rain_hours) is not None:
        return CAUTION
    return CLEAR


def is_all_clear(wind: list[float], rain: list[float], clear_wind: float, clear_rain: float) -> bool:
    """All-clear after a storm alert (UC12): every hour has wind below clear_wind (39 km/h)
    and rain below clear_rain (7.5 mm/h). An empty forecast is never "clear"."""
    if not wind or not rain:
        return False
    return max(wind) < clear_wind and max(rain) < clear_rain


def has_ideal_weather_values(crop: dict) -> bool:
    """hasIdealWeatherValues(): the planting check needs the ideal temperature range and max rainfall."""
    return all(crop.get(key) is not None for key in ("ideal_temp_min", "ideal_temp_max", "max_rainfall"))


def daily_totals(temperature: list[float], rain: list[float]) -> list[dict]:
    """Split hourly values into days of 24 hours: average temperature and total rain per day."""
    days = []
    for start in range(0, min(len(temperature), len(rain)), 24):
        temps, rains = temperature[start : start + 24], rain[start : start + 24]
        days.append({"average_temp": sum(temps) / len(temps), "rain_total": sum(rains)})
    return days


def is_ideal_day(day: dict, crop: dict) -> bool:
    return (
        float(crop["ideal_temp_min"]) <= day["average_temp"] <= float(crop["ideal_temp_max"])
        and day["rain_total"] <= float(crop["max_rainfall"])
    )


def check_planting(crop: dict, wind: list[float], rain: list[float], temperature: list[float], limits: Thresholds) -> dict:
    """checkPlanting(crop) over whole days of forecast. The crop must have ideal weather values."""
    level = weather_level(wind, rain, limits)
    days = daily_totals(temperature, rain)
    days_not_ideal = sum(1 for day in days if not is_ideal_day(day, crop))

    if level == STORM:
        result = NOT_RECOMMENDED
    elif level == CAUTION or days_not_ideal > 0:
        result = MODERATELY_RECOMMENDED
    else:
        result = RECOMMENDED

    return {
        "result": result,
        "level": level,
        "days": len(days),
        "days_not_ideal": days_not_ideal,
        # The numbers shown under the result, like the wireframe: "Next 7 days: 24-31 °C and 18 mm rain".
        "temp_min": round(min(temperature)) if temperature else None,
        "temp_max": round(max(temperature)) if temperature else None,
        "rain_total": round(sum(rain)),
    }


def check_harvest(today: date, estimated_harvest_date: date, early_harvest_start: date, storm_forecast: bool) -> str:
    """checkHarvest(entry)."""
    if today >= estimated_harvest_date:
        return RECOMMENDED
    if today >= early_harvest_start and storm_forecast:
        return MODERATELY_RECOMMENDED
    return NOT_RECOMMENDED_YET


def crop_advice(share_of_harvest_time_passed: float, early_share: float) -> str:
    """getCropAdvice(entry) during a storm: "Harvest early if mature" from 85% of the harvest time (1 - 15%)."""
    return HARVEST_EARLY if share_of_harvest_time_passed >= 1 - early_share else PROTECT_CROP
