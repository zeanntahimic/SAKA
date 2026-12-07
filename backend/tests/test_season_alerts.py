"""Seasonal planting alerts (UC11): only on the 1st, advice from the 7-day forecast, one alert per user."""

from datetime import date, datetime

import pytest

from business import season_alerts as se
from data import app_config, crops, locations, notification_settings, notifications, season_alerts, users
from services import clock, push, weather_data
from services.weather_rules import Thresholds

FIRST = date(2027, 6, 1)
LIMITS = Thresholds(storm_wind=62, storm_rain=15, storm_rain_hours=2, caution_wind=39, caution_rain=7.5, caution_rain_hours=2)
TALISAY = {"psgc_code": "0702250000", "city_municipality": "City of Talisay"}


def forecast(wind=10.0):
    hours = 7 * 24
    return weather_data.Forecast(
        psgc_code=TALISAY["psgc_code"],
        retrieved_at=datetime(2027, 6, 1, 5, tzinfo=clock.MANILA),
        hourly_wind=[wind] * hours,
        hourly_rain=[0.0] * hours,
        hourly_temperature=[27.0] * hours,
    )


class Fakes:
    def __init__(self, monkeypatch):
        self.starting = [{"crop_id": 2, "name_english": "Eggplant"}, {"crop_id": 3, "name_english": "Okra"}]
        self.forecast = forecast()
        self.saved, self.alerts = [], []
        self.already_sent = False
        monkeypatch.setattr(se, "thresholds", lambda: LIMITS)
        monkeypatch.setattr(app_config, "get_number", lambda key: 7)
        monkeypatch.setattr(crops, "season_starts_in", lambda month: self.starting)
        monkeypatch.setattr(users, "farm_locations_in_use", lambda: [TALISAY["psgc_code"]])
        monkeypatch.setattr(users, "ids_in_location", lambda psgc: ["jose", "maria"])
        monkeypatch.setattr(locations, "get_many", lambda codes: [TALISAY])
        monkeypatch.setattr(season_alerts, "sent_on", lambda psgc, day: self.already_sent)
        monkeypatch.setattr(season_alerts, "add", lambda row: self.alerts.append(row) or {**row, "alert_id": 1})
        monkeypatch.setattr(weather_data, "get_forecast", lambda psgc, real_only=False: self.forecast)
        monkeypatch.setattr(notification_settings, "is_on", lambda user, setting: True)
        monkeypatch.setattr(notifications, "add", lambda row: self.saved.append(row) or row)
        monkeypatch.setattr(push, "send", lambda *args: 0)
        monkeypatch.setattr(clock, "now", lambda: datetime(2027, 6, 1, 6, tzinfo=clock.MANILA))


@pytest.fixture
def fakes(monkeypatch):
    return Fakes(monkeypatch)


def test_only_on_the_first_of_the_month(fakes):
    assert se.send_season_alerts(date(2027, 6, 2)) == 0
    assert fakes.saved == []


def test_clear_week_is_a_good_time_to_plant_and_crops_are_combined(fakes):
    assert se.send_season_alerts(FIRST) == 2
    assert {row["message"] for row in fakes.saved} == {
        "Planting season starts for Eggplant and Okra. Good time to plant: the next 7 days look clear."
    }
    assert fakes.saved[0]["open_target"] == "/farmer/crops"
    assert fakes.alerts == [{"psgc_code": TALISAY["psgc_code"], "crops": [2, 3], "advice_level": "Clear", "sent_date": "2027-06-01"}]


def test_caution_and_storm_advice(fakes):
    fakes.forecast = forecast(wind=45)
    se.send_season_alerts(FIRST)
    assert "Plant with care" in fakes.saved[0]["message"]
    fakes.saved.clear()
    fakes.forecast = forecast(wind=70)
    se.send_season_alerts(FIRST)
    assert "Wait before planting" in fakes.saved[0]["message"]


def test_one_crop_opens_its_details(fakes):
    fakes.starting = fakes.starting[:1]
    se.send_season_alerts(FIRST)
    assert fakes.saved[0]["open_target"] == "/farmer/crops/2"


def test_no_crop_starts_this_month(fakes):
    fakes.starting = []
    assert se.send_season_alerts(FIRST) == 0


def test_not_sent_twice_on_the_same_day(fakes):
    fakes.already_sent = True
    assert se.send_season_alerts(FIRST) == 0


def test_crop_list_wording():
    assert se.crop_list(["Okra"]) == "Okra"
    assert se.crop_list(["Okra", "Pechay", "Mustard"]) == "Okra, Pechay and Mustard"
