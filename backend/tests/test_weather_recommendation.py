"""Check Planting and Check Harvest (UC9) and the Weather Data Service fallback, with small fakes."""

from datetime import datetime, timedelta

import pytest
from fastapi.testclient import TestClient

import main
from access import CurrentUser, get_current_user
from data import app_config, crops, locations, my_crops, usage_events, weather_checks, weather_forecasts
from services import clock, weather_data

NOW = datetime(2026, 12, 5, 9, 30, tzinfo=clock.MANILA)
FARMER = CurrentUser(user_id="farmer-1", role="farmer", admin_status=None, psgc_code="0730600000", language="English")
PECHAY = {"crop_id": 4, "days_to_harvest": 35, "is_hidden": False, "ideal_temp_min": 18, "ideal_temp_max": 22, "max_rainfall": 30}
CONFIG = {
    "storm_wind": 62, "storm_rain": 15, "storm_rain_hours": 2,
    "caution_wind": 39, "caution_rain": 7.5, "caution_rain_hours": 2,
    "planting_window_days": 7, "harvest_window_days": 3, "early_harvest_share": 0.15,
}


def saved_forecast(retrieved_at=NOW, wind=10.0, rain=0.0, temp=20.0):
    """A forecast row as Supabase returns it (168 hours from midnight of retrieved_at)."""
    return {
        "forecast_id": 1,
        "psgc_code": "0730600000",
        "retrieved_at": retrieved_at.isoformat(),
        "hourly_wind": [wind] * 168,
        "hourly_rain": [rain] * 168,
        "hourly_temperature": [temp] * 168,
        "source": "Open-Meteo",
    }


class Fakes:
    def __init__(self, monkeypatch):
        self.forecast = saved_forecast()
        self.checks, self.events, self.added_forecasts = [], [], []
        self.entries = {}
        self.open_meteo_works = True
        monkeypatch.setattr(clock, "now", lambda: NOW)
        monkeypatch.setattr(clock, "today", lambda: NOW.date())
        monkeypatch.setattr(app_config, "get_number", lambda key: CONFIG.get(key))
        monkeypatch.setattr(app_config, "get_numbers", lambda keys: {key: CONFIG.get(key) for key in keys})
        monkeypatch.setattr(crops, "get", lambda crop_id: {4: PECHAY, 5: {**PECHAY, "crop_id": 5, "max_rainfall": None}}.get(crop_id))
        monkeypatch.setattr(my_crops, "get", lambda entry_id: self.entries.get(entry_id))
        monkeypatch.setattr(weather_forecasts, "latest", lambda psgc: self.forecast)
        monkeypatch.setattr(weather_forecasts, "add", self.add_forecast)
        monkeypatch.setattr(locations, "get", lambda psgc: {"psgc_code": psgc, "latitude": 10.3, "longitude": 123.9})
        monkeypatch.setattr(weather_data, "fetch_open_meteo", self.open_meteo)
        monkeypatch.setattr(weather_checks, "add", lambda check: self.checks.append(check) or check)
        monkeypatch.setattr(usage_events, "add", lambda **event: self.events.append(event))

    def open_meteo(self, latitude, longitude):
        if not self.open_meteo_works:
            raise ConnectionError("no internet")
        return {"hourly_wind": [5.0] * 168, "hourly_rain": [0.0] * 168, "hourly_temperature": [20.0] * 168}

    def add_forecast(self, row):
        row = {**row, "forecast_id": 2}
        self.added_forecasts.append(row)
        return row


@pytest.fixture
def fakes(monkeypatch):
    main.app.dependency_overrides[get_current_user] = lambda: FARMER
    yield Fakes(monkeypatch)
    main.app.dependency_overrides.clear()


client = TestClient(main.app)


# --- Check Planting -------------------------------------------------------------------


def test_planting_check_recommended_is_saved_and_counted(fakes):
    body = client.post("/weather/planting-check", json={"crop_id": 4}).json()
    assert body["available"] is True and body["result"] == "Recommended"
    assert body["outdated"] is False and body["days"] == 7
    assert fakes.checks[0]["check_type"] == "planting" and fakes.checks[0]["result"] == "Recommended"
    assert fakes.events == [{"event_type": "weather check", "crop_id": 4, "psgc_code": "0730600000", "search_text": None}]


def test_planting_check_storm_is_not_recommended(fakes):
    fakes.forecast = saved_forecast(wind=70)
    assert client.post("/weather/planting-check", json={"crop_id": 4}).json()["result"] == "Not Recommended"


def test_crop_without_ideal_values_says_check_not_available(fakes):
    body = client.post("/weather/planting-check", json={"crop_id": 5}).json()
    assert body == {"available": False, "message": "Weather check is not available for this crop."}
    assert fakes.checks == []


def test_unknown_crop_is_404(fakes):
    assert client.post("/weather/planting-check", json={"crop_id": 99}).status_code == 404


# --- Weather Data Service --------------------------------------------------------------


def test_fresh_saved_forecast_is_reused(fakes):
    client.post("/weather/planting-check", json={"crop_id": 4})
    assert fakes.added_forecasts == []


def test_old_forecast_is_replaced_by_a_new_one(fakes):
    fakes.forecast = saved_forecast(retrieved_at=NOW - timedelta(hours=4))
    body = client.post("/weather/planting-check", json={"crop_id": 4}).json()
    assert len(fakes.added_forecasts) == 1
    assert body["outdated"] is False


def test_open_meteo_down_uses_last_saved_forecast_and_shows_its_date(fakes):
    old = NOW - timedelta(days=1)
    fakes.forecast = saved_forecast(retrieved_at=old)
    fakes.open_meteo_works = False
    body = client.post("/weather/planting-check", json={"crop_id": 4}).json()
    assert body["outdated"] is True
    assert datetime.fromisoformat(body["forecast_date"]) == old
    assert body["days"] == 6  # yesterday's 7-day forecast has 6 days left


def test_no_forecast_at_all_is_503(fakes):
    fakes.forecast = None
    fakes.open_meteo_works = False
    response = client.post("/weather/planting-check", json={"crop_id": 4})
    assert response.status_code == 503
    assert response.json()["detail"]["code"] == "forecast_unavailable"


# --- Check Harvest ----------------------------------------------------------------------


def add_entry(fakes, planting, harvest, early, user="farmer-1"):
    fakes.entries[7] = {
        "entry_id": 7, "user_id": user, "crop_id": 4,
        "planting_date": planting, "estimated_harvest_date": harvest, "early_harvest_start": early,
    }


def test_harvest_date_arrived_is_recommended(fakes):
    add_entry(fakes, "2026-10-31", "2026-12-05", "2026-11-29")
    body = client.post("/weather/harvest-check", json={"entry_id": 7}).json()
    assert body["result"] == "Recommended" and body["storm_expected"] is None
    assert fakes.checks[0]["entry_id"] == 7 and fakes.checks[0]["check_type"] == "harvest"


def test_early_window_and_storm_in_3_days_is_moderately_recommended(fakes):
    add_entry(fakes, "2026-11-03", "2026-12-08", "2026-12-02")
    row = saved_forecast()
    row["hourly_wind"][9 + 30] = 70  # 30 hours from now: 6 Dec, 3:00 PM
    fakes.forecast = row
    body = client.post("/weather/harvest-check", json={"entry_id": 7}).json()
    assert body["result"] == "Moderately Recommended"
    assert datetime.fromisoformat(body["storm_expected"]) == datetime(2026, 12, 6, 15, tzinfo=clock.MANILA)
    assert body["advice"] == "Harvest early if mature"  # 32 of 35 days = 91%


def test_storm_after_3_days_does_not_count(fakes):
    add_entry(fakes, "2026-11-03", "2026-12-08", "2026-12-02")
    row = saved_forecast()
    row["hourly_wind"][9 + 80] = 70  # more than 72 hours away
    fakes.forecast = row
    assert client.post("/weather/harvest-check", json={"entry_id": 7}).json()["result"] == "Not Recommended yet"


def test_someone_elses_entry_is_404(fakes):
    add_entry(fakes, "2026-11-03", "2026-12-08", "2026-12-02", user="someone-else")
    assert client.post("/weather/harvest-check", json={"entry_id": 7}).status_code == 404


# --- Home screen weather ------------------------------------------------------------------


def test_home_weather_shows_now_four_days_and_levels(fakes):
    row = saved_forecast(temp=28)
    row["hourly_temperature"][9] = 29  # this hour
    row["hourly_wind"][9 + 50] = 45    # caution in 50 hours (inside the 3 days)
    fakes.forecast = row
    body = client.get("/weather/home").json()
    assert body["now"]["temperature"] == 29
    assert [day["date"] for day in body["days"]] == ["2026-12-06", "2026-12-07", "2026-12-08", "2026-12-09"]
    assert body["storm_level"] == "Caution" and body["storm_expected"] is None
    assert body["planting_level"] == "Caution"
    assert fakes.checks == [] and fakes.events == []  # not a weather check


def test_home_weather_storm_gives_its_time(fakes):
    row = saved_forecast()
    row["hourly_wind"][9 + 20] = 80
    fakes.forecast = row
    body = client.get("/weather/home").json()
    assert body["storm_level"] == "Storm"
    assert datetime.fromisoformat(body["storm_expected"]) == datetime(2026, 12, 6, 5, tzinfo=clock.MANILA)


# --- Weather descriptions (C37) --------------------------------------------------------------


def test_weather_codes_become_words():
    assert weather_data.describe({"weather_code": [0]}) == "clear"
    assert weather_data.describe({"weather_code": [2]}) == "partly_cloudy"
    assert weather_data.describe({"weather_code": [3, 61, 2]}) == "light_rain"  # the worst hour of the day
    assert weather_data.describe({"weather_code": [63, 95, 1]}) == "thunderstorm"
    assert weather_data.describe({"weather_code": [55, 3]}) == "drizzle"


def test_forecast_without_codes_is_described_from_numbers():
    assert weather_data.describe({"weather_code": [], "rain": [0, 9.0], "wind": [10]}) == "heavy_rain"
    assert weather_data.describe({"rain": [3.0], "wind": [10]}) == "rain"
    assert weather_data.describe({"rain": [0.5], "wind": [10]}) == "light_rain"
    assert weather_data.describe({"rain": [0.0], "wind": [45]}) == "windy"
    assert weather_data.describe({"rain": [0.0], "wind": [10]}) is None  # cloudiness unknown: show nothing


def test_home_weather_has_descriptions(fakes):
    row = saved_forecast()
    row["hourly_weather_code"] = [2] * 168
    row["hourly_weather_code"][9] = 1          # this hour: mostly clear
    row["hourly_weather_code"][24 + 15] = 95   # tomorrow 3:00 PM: thunderstorm
    fakes.forecast = row
    body = client.get("/weather/home").json()
    assert body["now"]["description"] == "mostly_clear"
    assert [day["description"] for day in body["days"]] == ["thunderstorm", "partly_cloudy", "partly_cloudy", "partly_cloudy"]


def test_open_meteo_weather_codes_are_saved(monkeypatch):
    class Answer:
        def raise_for_status(self):
            pass

        def json(self):
            return {"hourly": {"wind_speed_10m": [5], "precipitation": [None], "temperature_2m": [27], "weather_code": [3]}}

    monkeypatch.setattr(weather_data.httpx, "get", lambda *args, **kwargs: Answer())
    assert weather_data.fetch_open_meteo(10.3, 123.9)["hourly_weather_code"] == [3]
