"""Infrastructure Services: Weather Data Service (CLAUDE.md section 5 "Forecasts", Lucid "Weather forecast" states).

Gets the 7-day hourly forecast for a location (psgc_code) from Open-Meteo (free, no key) and saves it in
weather_forecasts. A forecast younger than 3 hours is reused (the scheduler will refresh every 3 hours, UC12).
If Open-Meteo cannot be reached, the last saved forecast is used and marked `outdated`, so the
screen can show its date ("Using Last Saved Forecast").

The hourly lists start at midnight (Philippine time) of the day the forecast was retrieved, because
Open-Meteo is asked for `timezone=Asia/Manila`. That is how the hours are matched to dates below.

Demo mode (DEMO_MODE=true in .env, business/demo.py): an admin can simulate the weather of a location.
The simulated forecast is kept in the backend's memory only (never saved in weather_forecasts) and is
returned by get_forecast() for that location, so Home and the planting/harvest checks show it too.
The real scheduled jobs never use it: the storm check calls refresh() and the season check asks for
real_only. "Reset demo" (or restarting the backend) goes back to Open-Meteo.

Weather descriptions (C37, 9 Dec 2026): Open-Meteo's hourly weather_code (WMO code) is saved too, and
describe() turns some hours into one word for the Home screen ("partly_cloudy", "rain", ...; the app
translates them). Like Open-Meteo's own daily summary, a day gets the worst weather of its hours.
Forecasts without codes (saved before C37, or simulated in demo mode) are described from the rain
and wind numbers instead. Descriptions are only for showing: the rule engine never uses them.
"""

from dataclasses import dataclass, field
from datetime import date, datetime, timedelta

import httpx

import config
from data import locations, weather_forecasts
from services import clock

OPEN_METEO_URL = "https://api.open-meteo.com/v1/forecast"
FORECAST_DAYS = 7
MAX_AGE = timedelta(hours=3)
TIMEOUT_SECONDS = 15


class ForecastUnavailable(Exception):
    """Open-Meteo failed and no forecast was ever saved for this location."""


@dataclass
class Forecast:
    psgc_code: str
    retrieved_at: datetime          # Philippine time
    hourly_wind: list[float]        # km/h
    hourly_rain: list[float]        # mm in each hour
    hourly_temperature: list[float]  # °C
    hourly_weather_code: list[int] = field(default_factory=list)  # WMO codes (empty = not saved)
    outdated: bool = False          # True = Open-Meteo failed, this is the last saved forecast
    simulated: bool = False         # True = demo mode, made up by an admin (not Open-Meteo)

    @property
    def first_hour(self) -> datetime:
        return self.retrieved_at.replace(hour=0, minute=0, second=0, microsecond=0)

    def _slice(self, start: int, end: int) -> dict:
        start, end = max(start, 0), max(end, 0)
        return {
            "wind": self.hourly_wind[start:end],
            "rain": self.hourly_rain[start:end],
            "temperature": self.hourly_temperature[start:end],
            "weather_code": self.hourly_weather_code[start:end],
        }

    def next_hours(self, now: datetime, hours: int) -> dict:
        """The hours from the current hour onward (for the 3-day storm look-ahead)."""
        start = int((now - self.first_hour).total_seconds() // 3600)
        return self._slice(start, start + hours)

    def next_days(self, today: date, days: int) -> dict:
        """Whole days from today onward (for the 7-day planting check). Fewer if the forecast is old."""
        start = (today - self.first_hour.date()).days * 24
        return self._slice(start, start + days * 24)

    def time_of_hour(self, now: datetime, index_from_now: int) -> datetime:
        """The clock time of an hour found by next_hours()."""
        current = now.replace(minute=0, second=0, microsecond=0)
        return current + timedelta(hours=index_from_now)


def _from_row(row: dict, outdated: bool) -> Forecast:
    return Forecast(
        psgc_code=row["psgc_code"],
        retrieved_at=datetime.fromisoformat(row["retrieved_at"]).astimezone(clock.MANILA),
        hourly_wind=[float(value) for value in row["hourly_wind"]],
        hourly_rain=[float(value) for value in row["hourly_rain"]],
        hourly_temperature=[float(value) for value in row["hourly_temperature"]],
        hourly_weather_code=[int(value) for value in row.get("hourly_weather_code") or []],
        outdated=outdated,
    )


def fetch_open_meteo(latitude: float, longitude: float) -> dict:
    """One call to Open-Meteo. Raises on any network or data problem."""
    response = httpx.get(
        OPEN_METEO_URL,
        params={
            "latitude": latitude,
            "longitude": longitude,
            "hourly": "wind_speed_10m,precipitation,temperature_2m,weather_code",
            "wind_speed_unit": "kmh",
            "forecast_days": FORECAST_DAYS,
            "timezone": "Asia/Manila",
        },
        timeout=TIMEOUT_SECONDS,
    )
    response.raise_for_status()
    hourly = response.json()["hourly"]
    # Open-Meteo can leave a gap as null; count it as no wind / no rain rather than failing.
    return {
        "hourly_wind": [value or 0 for value in hourly["wind_speed_10m"]],
        "hourly_rain": [value or 0 for value in hourly["precipitation"]],
        "hourly_temperature": hourly["temperature_2m"],
        "hourly_weather_code": [value or 0 for value in hourly.get("weather_code") or []],
    }


# Demo mode: simulated forecasts by psgc_code (memory only).
_simulated: dict[str, Forecast] = {}


def simulate(forecast: Forecast) -> None:
    if not config.DEMO_MODE:
        raise RuntimeError("Demo mode is off (DEMO_MODE in .env)")
    _simulated[forecast.psgc_code] = forecast


def simulated_forecast(psgc_code: str) -> Forecast | None:
    return _simulated.get(psgc_code) if config.DEMO_MODE else None


def clear_simulations() -> None:
    _simulated.clear()


def get_forecast(psgc_code: str, real_only: bool = False) -> Forecast:
    """getNextDays(): the saved forecast if fresh, else a new one; the last saved one if Open-Meteo fails.
    In demo mode, a simulated forecast for this location comes first (unless real_only)."""
    simulated = None if real_only else simulated_forecast(psgc_code)
    if simulated is not None:
        return simulated
    saved = weather_forecasts.latest(psgc_code)
    now = clock.now()
    if saved:
        forecast = _from_row(saved, outdated=False)
        if now - forecast.retrieved_at < MAX_AGE:
            return forecast
    return refresh(psgc_code, saved)


def refresh(psgc_code: str, saved: dict | None = None) -> Forecast:
    """Fetch and save a new forecast (also used by the scheduler later)."""
    location = locations.get(psgc_code)
    try:
        if location is None:
            raise ValueError(f"Unknown location {psgc_code}")
        hourly = fetch_open_meteo(float(location["latitude"]), float(location["longitude"]))
        row = weather_forecasts.add(
            {"psgc_code": psgc_code, "retrieved_at": clock.now().isoformat(), "source": "Open-Meteo", **hourly}
        )
        row.setdefault("hourly_weather_code", hourly.get("hourly_weather_code", []))
        return _from_row(row, outdated=False)
    except Exception:
        saved = saved if saved is not None else weather_forecasts.latest(psgc_code)
        if saved is None:
            raise ForecastUnavailable(psgc_code)
        return _from_row(saved, outdated=True)


# --- Weather descriptions (C37) ------------------------------------------------------------------------

# From mildest to worst: a day is described by the worst weather of its hours.
DESCRIPTIONS = (
    "clear", "mostly_clear", "partly_cloudy", "cloudy", "fog", "windy",
    "drizzle", "light_rain", "showers", "rain", "heavy_rain", "thunderstorm",
)

# WMO weather codes used by Open-Meteo (https://open-meteo.com/en/docs, "WMO Weather interpretation codes").
# Snow and freezing codes do not happen in Cebu; they count as rain.
WMO_CODES = {
    0: "clear", 1: "mostly_clear", 2: "partly_cloudy", 3: "cloudy", 45: "fog", 48: "fog",
    51: "drizzle", 53: "drizzle", 55: "drizzle", 56: "drizzle", 57: "drizzle",
    61: "light_rain", 63: "rain", 65: "heavy_rain", 66: "light_rain", 67: "heavy_rain",
    71: "light_rain", 73: "rain", 75: "heavy_rain", 77: "light_rain",
    80: "showers", 81: "showers", 82: "heavy_rain", 85: "showers", 86: "showers",
    95: "thunderstorm", 96: "thunderstorm", 99: "thunderstorm",
}

# Only for forecasts without codes: usual rain intensity groups (mm per hour) and SAKA's caution wind.
HEAVY_RAIN_MM = 7.5
RAIN_MM = 2.5
LIGHT_RAIN_MM = 0.2
WINDY_KMH = 39


def _worst(descriptions: list[str]) -> str | None:
    found = [d for d in descriptions if d in DESCRIPTIONS]
    return max(found, key=DESCRIPTIONS.index) if found else None


def describe(hours: dict) -> str | None:
    """One word for some hours of a forecast (a slice from next_hours / next_days), or None if unknown."""
    codes = hours.get("weather_code") or []
    if codes:
        return _worst([WMO_CODES.get(int(code), "cloudy") for code in codes])
    rain = max(hours.get("rain") or [0])
    wind = max(hours.get("wind") or [0])
    if rain >= HEAVY_RAIN_MM:
        return "heavy_rain"
    if rain >= RAIN_MM:
        return "rain"
    if rain >= LIGHT_RAIN_MM:
        return "light_rain"
    if wind >= WINDY_KMH:
        return "windy"
    return None
