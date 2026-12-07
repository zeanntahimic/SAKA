"""Storm alerts (UC12): when a location is checked, who gets which message, and the all-clear."""

from datetime import date, datetime

import pytest

from business import storm_alerts as sa
from data import app_config, locations, my_crops, notification_settings, notifications, storm_alerts, users
from services import clock, push, weather_data
from services.weather_rules import Thresholds

NOW = datetime(2026, 12, 6, 9, 0, tzinfo=clock.MANILA)
LIMITS = Thresholds(storm_wind=62, storm_rain=15, storm_rain_hours=2, caution_wind=39, caution_rain=7.5, caution_rain_hours=2)
TALISAY = {"psgc_code": "0702250000", "city_municipality": "City of Talisay", "storm_alert_level": "Clear"}


def entry(user, name, planted, harvest):
    return {"entry_id": hash((user, name)) % 1000, "user_id": user, "planting_date": planted, "estimated_harvest_date": harvest, "crops": {"name_english": name}}


def forecast(wind=10.0, rain=0.0):
    """A forecast retrieved at midnight today, 7 days of the same weather."""
    hours = 7 * 24
    return weather_data.Forecast(
        psgc_code=TALISAY["psgc_code"],
        retrieved_at=NOW.replace(hour=0),
        hourly_wind=[wind] * hours,
        hourly_rain=[rain] * hours,
        hourly_temperature=[27.0] * hours,
    )


class Fakes:
    def __init__(self, monkeypatch):
        self.forecast = forecast()
        self.location = dict(TALISAY)
        self.people = ["farmer-with-crops", "farmer-no-crops"]
        self.entries = [
            entry("farmer-with-crops", "Pechay", "2026-11-15", "2026-12-30"),   # 21 of 45 days = 47%: protect
            entry("farmer-with-crops", "Okra", "2026-10-01", "2026-12-07"),     # 66 of 67 days = 99%: harvest early
        ]
        self.saved, self.alerts, self.levels = [], [], []
        self.turned_off: set[str] = set()
        monkeypatch.setattr(sa, "thresholds", lambda: LIMITS)
        monkeypatch.setattr(app_config, "get_numbers", lambda keys: {"clear_wind": 39, "clear_rain": 7.5})
        monkeypatch.setattr(app_config, "get_number", lambda key: 0.15)
        monkeypatch.setattr(weather_data, "refresh", lambda psgc: self.forecast)
        monkeypatch.setattr(users, "farm_locations_in_use", lambda: [TALISAY["psgc_code"]])
        monkeypatch.setattr(users, "ids_in_location", lambda psgc: self.people)
        monkeypatch.setattr(locations, "get_many", lambda codes: [self.location])
        monkeypatch.setattr(locations, "set_storm_alert_level", lambda psgc, level: self.levels.append(level))
        monkeypatch.setattr(my_crops, "for_users", lambda ids: [e for e in self.entries if e["user_id"] in ids])
        monkeypatch.setattr(storm_alerts, "add", lambda row: self.alerts.append(row) or {**row, "alert_id": len(self.alerts)})
        monkeypatch.setattr(notification_settings, "is_on", lambda user, setting: user not in self.turned_off)
        monkeypatch.setattr(notifications, "add", lambda row: self.saved.append(row) or row)
        monkeypatch.setattr(push, "send", lambda *args: 0)
        monkeypatch.setattr(clock, "now", lambda: NOW)

    def message_for(self, user):
        return next(row for row in self.saved if row["user_id"] == user)


@pytest.fixture
def fakes(monkeypatch):
    return Fakes(monkeypatch)


# --- when a location is checked -------------------------------------------------------------


def test_checked_every_3_hours_and_every_hour_during_a_storm():
    assert sa.is_due("Clear", 9) and not sa.is_due("Clear", 10)
    assert sa.is_due("Storm", 10)


def test_not_checked_between_the_3_hour_runs(fakes):
    fakes.forecast = forecast(wind=70)
    assert sa.run_storm_checks(NOW.replace(hour=10)) == {}
    assert fakes.saved == []


# --- storm alert and advisory ----------------------------------------------------------------


def test_storm_sends_crop_advice_and_an_advisory(fakes):
    fakes.forecast = forecast(wind=70)
    sa.run_storm_checks(NOW)
    with_crops = fakes.message_for("farmer-with-crops")
    assert with_crops["notification_type"] == "storm alert"
    assert with_crops["message"] == (
        "Storm alert in City of Talisay. Strong winds expected today. "
        "Pechay: protect your crop. Okra: harvest early if mature."
    )
    assert with_crops["open_target"] == "/farmer/my-crops"
    advisory = fakes.message_for("farmer-no-crops")
    assert advisory["notification_type"] == "storm advisory"
    assert advisory["message"] == "Storm expected in City of Talisay. Strong winds expected today. Planting is not recommended for now."
    assert [row["alert_type"] for row in fakes.alerts] == ["storm alert", "advisory"]
    assert fakes.levels == ["Storm"]


def test_heavy_rain_for_two_hours_later_in_the_week():
    hours = {"wind": [10.0] * 72, "rain": [0.0] * 72}
    assert sa.cause_text(hours["wind"], hours["rain"], LIMITS) == "Heavy rain"
    assert sa.when_text(datetime(2026, 12, 7, 3, tzinfo=clock.MANILA), NOW) == "tomorrow"
    assert sa.when_text(datetime(2026, 12, 8, 3, tzinfo=clock.MANILA), NOW) == "on Tue, Dec 8"


def test_caution_weather_sends_nothing(fakes):
    fakes.forecast = forecast(wind=45)
    assert sa.run_storm_checks(NOW) == {"City of Talisay": "clear"}
    assert fakes.saved == [] and fakes.levels == []


def test_weather_alerts_turned_off_gets_nothing(fakes):
    fakes.forecast = forecast(wind=70)
    fakes.turned_off.add("farmer-no-crops")
    sa.run_storm_checks(NOW)
    assert [row["user_id"] for row in fakes.saved] == ["farmer-with-crops"]


def test_not_alerted_again_while_the_storm_continues(fakes):
    fakes.location["storm_alert_level"] = "Storm"
    fakes.forecast = forecast(wind=70)
    assert sa.run_storm_checks(NOW.replace(hour=10)) == {"City of Talisay": "storm continues"}
    assert fakes.saved == []


# --- all-clear ------------------------------------------------------------------------------


def test_all_clear_when_back_below_39_kmh_and_7_5_mm(fakes):
    fakes.location["storm_alert_level"] = "Storm"
    sa.run_storm_checks(NOW.replace(hour=10))
    assert {row["message"] for row in fakes.saved} == {"The weather in City of Talisay is back to normal."}
    assert {row["notification_type"] for row in fakes.saved} == {"all-clear"}
    assert fakes.levels == ["Clear"]


def test_no_all_clear_while_still_caution(fakes):
    fakes.location["storm_alert_level"] = "Storm"
    fakes.forecast = forecast(rain=8)
    assert sa.run_storm_checks(NOW.replace(hour=10)) == {"City of Talisay": "storm continues"}


# --- SMS copies (UC10) -------------------------------------------------------------------------


def test_storm_and_all_clear_are_texted_to_subscribers(fakes, monkeypatch, no_real_sms):
    from data import sms_subscriptions

    phones = {"farmer-with-crops": "+639171111111", "farmer-no-crops": "+639172222222"}
    monkeypatch.setattr(
        sms_subscriptions, "active_for_users",
        lambda ids, sms_type: {u: {"subscription_id": 1, "phone_number": phones[u], "language": "en"} for u in ids if u in phones},
    )
    fakes.forecast = forecast(wind=70)
    sa.run_storm_checks(NOW)
    texts = {row["phone_number"]: row["message"] for row in no_real_sms.rows}
    assert texts["+639171111111"] == (
        "SAKA: Storm alert in City of Talisay. Pechay: protect your crop, Okra: harvest early if mature. "
        "Open the app for details. Reply STOP to stop"
    )
    assert texts["+639172222222"].startswith("SAKA: Storm expected in City of Talisay. Planting is not recommended")

    no_real_sms.rows.clear()
    fakes.location["storm_alert_level"] = "Storm"
    fakes.forecast = forecast(wind=10)
    sa.run_storm_checks(NOW)
    assert len(no_real_sms.rows) == 2 and all("back to normal" in row["message"] for row in no_real_sms.rows)
