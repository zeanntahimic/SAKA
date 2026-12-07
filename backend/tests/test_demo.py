"""Demo mode (showcase): hidden when off; when on, simulated weather goes through the real rule engine,
and every demo push and SMS says [DEMO] and reaches only test users. Nothing real is sent."""

from datetime import datetime

import pytest
from fastapi.testclient import TestClient

import config
import main
from access import CurrentUser, get_current_user
from business import demo, season_alerts, storm_alerts
from data import app_config, crops, locations, my_crops, notification_settings, notifications, sms_subscriptions, users
from data import storm_alerts as storm_alert_rows
from data import season_alerts as season_alert_rows
from services import clock, push, weather_data, weather_rules
from services.weather_rules import Thresholds

NOW = datetime(2026, 12, 8, 9, 0, tzinfo=clock.MANILA)
LIMITS = Thresholds(storm_wind=62, storm_rain=15, storm_rain_hours=2, caution_wind=39, caution_rain=7.5, caution_rain_hours=2)
TALISAY = {"psgc_code": "0702250000", "city_municipality": "City of Talisay", "province": "Cebu", "storm_alert_level": "Clear"}
ADMIN = CurrentUser(user_id="admin-1", role="admin", admin_status="Active", psgc_code=TALISAY["psgc_code"], language="English")
FARMER = CurrentUser(user_id="farmer-1", role="farmer", admin_status=None, psgc_code=TALISAY["psgc_code"], language="English")

client = TestClient(main.app)


def never(*args, **kwargs):
    raise AssertionError("demo mode must not touch the real alert records")


class Fakes:
    def __init__(self, monkeypatch, no_real_sms):
        self.sms = no_real_sms
        self.pushed: list[dict] = []
        # Two test users in Talisay (one with a planted crop) and a real farmer who must get nothing.
        self.test_ids = ["test-with-crop", "test-no-crop"]
        self.real_ids = ["real-farmer"]
        self.entries = [{"entry_id": 1, "user_id": "test-with-crop", "planting_date": "2026-10-01",
                         "estimated_harvest_date": "2026-12-10", "crops": {"name_english": "Okra", "name_cebuano": "Okra"}}]
        monkeypatch.setattr(config, "DEMO_MODE", True)
        monkeypatch.setattr(clock, "now", lambda: NOW)
        monkeypatch.setattr(clock, "today", lambda: NOW.date())
        monkeypatch.setattr(demo, "thresholds", lambda: LIMITS)
        monkeypatch.setattr(season_alerts, "thresholds", lambda: LIMITS)
        monkeypatch.setattr(app_config, "get_numbers", lambda keys: {"clear_wind": 39, "clear_rain": 7.5})
        monkeypatch.setattr(app_config, "get_number", lambda key: {"early_harvest_share": 0.15}.get(key))
        monkeypatch.setattr(locations, "get", lambda code: TALISAY if code == TALISAY["psgc_code"] else None)
        monkeypatch.setattr(locations, "get_many", lambda codes: [TALISAY])
        monkeypatch.setattr(locations, "set_storm_alert_level", never)
        monkeypatch.setattr(storm_alert_rows, "add", never)
        monkeypatch.setattr(season_alert_rows, "add", never)
        monkeypatch.setattr(users, "get", lambda user_id: {"user_id": user_id, "psgc_code": TALISAY["psgc_code"]})
        monkeypatch.setattr(users, "ids_in_location", lambda code: self.test_ids + self.real_ids)
        monkeypatch.setattr(users, "farm_locations_in_use", lambda: [TALISAY["psgc_code"]])
        monkeypatch.setattr(sms_subscriptions, "test_user_ids", lambda: list(self.test_ids))
        monkeypatch.setattr(sms_subscriptions, "active_for_users", self.subscribers)
        monkeypatch.setattr(my_crops, "for_users", lambda ids: [e for e in self.entries if e["user_id"] in ids])
        monkeypatch.setattr(notification_settings, "is_on", lambda user, setting: True)
        monkeypatch.setattr(notifications, "add", lambda row: self.pushed.append(row) or row)
        monkeypatch.setattr(push, "send", lambda *args: 0)
        monkeypatch.setattr(crops, "season_starts_in", lambda month: [{"crop_id": 7, "name_english": "Pechay", "name_cebuano": "Petsay"}] if month == 6 else [])
        main.app.dependency_overrides[get_current_user] = lambda: ADMIN

    def subscribers(self, user_ids, sms_type, test_only=False):
        everyone = {u: {"subscription_id": i, "phone_number": f"+63917000000{i}", "language": "en", "is_test": u in self.test_ids}
                    for i, u in enumerate(self.test_ids + self.real_ids)}
        return {u: sub for u, sub in everyone.items() if u in user_ids and (sub["is_test"] or not test_only)}

    def texts(self):
        return [row["message"] for row in self.sms.rows]


@pytest.fixture
def fakes(monkeypatch, no_real_sms):
    yield Fakes(monkeypatch, no_real_sms)
    main.app.dependency_overrides.clear()
    weather_data.clear_simulations()
    demo._levels.clear()
    demo._scenarios.clear()


def simulate(scenario):
    answer = client.post("/demo/weather", json={"psgc_code": TALISAY["psgc_code"], "scenario": scenario})
    assert answer.status_code == 200, answer.text
    return answer.json()


# --- Off: hidden and disabled ------------------------------------------------------------------------


def test_everything_is_hidden_when_demo_mode_is_off(monkeypatch):
    monkeypatch.setattr(config, "DEMO_MODE", False)
    main.app.dependency_overrides[get_current_user] = lambda: ADMIN
    try:
        for method, path, body in [("get", "/demo/status", None), ("post", "/demo/weather", {"psgc_code": "x", "scenario": "clear"}),
                                   ("post", "/demo/season", {"month": 6}), ("post", "/demo/reset", None)]:
            answer = getattr(client, method)(path, **({"json": body} if body else {}))
            assert answer.status_code == 404, path
    finally:
        main.app.dependency_overrides.clear()
    with pytest.raises(RuntimeError):
        weather_data.simulate(demo.scenario_forecast("x", demo.TYPHOON, NOW, LIMITS))


def test_a_simulation_left_over_is_ignored_when_demo_mode_is_off(monkeypatch):
    monkeypatch.setattr(config, "DEMO_MODE", True)
    weather_data.simulate(demo.scenario_forecast("0702250000", demo.TYPHOON, NOW, LIMITS))
    monkeypatch.setattr(config, "DEMO_MODE", False)
    assert weather_data.simulated_forecast("0702250000") is None
    weather_data.clear_simulations()


def test_only_admins(fakes):
    main.app.dependency_overrides[get_current_user] = lambda: FARMER
    assert client.get("/demo/status").status_code == 403


# --- Scenarios meet the unchanged thresholds ------------------------------------------------------------


@pytest.mark.parametrize("scenario,storm", [(demo.TYPHOON, True), (demo.HEAVY_RAIN, True), (demo.CLEAR_SKY, False)])
def test_scenarios_through_the_real_rule_engine(scenario, storm):
    hours = demo.scenario_forecast("x", scenario, NOW, LIMITS).next_hours(NOW, 72)
    assert (weather_rules.first_storm_hour(hours["wind"], hours["rain"], LIMITS) is not None) is storm
    assert weather_rules.is_all_clear(hours["wind"], hours["rain"], 39, 7.5) is (not storm)


def test_typhoon_wind_and_heavy_rain_causes():
    typhoon = demo.scenario_forecast("x", demo.TYPHOON, NOW, LIMITS).next_hours(NOW, 72)
    rain = demo.scenario_forecast("x", demo.HEAVY_RAIN, NOW, LIMITS).next_hours(NOW, 72)
    assert storm_alerts.cause_text(typhoon["wind"], typhoon["rain"], LIMITS) == "Strong winds and heavy rain"
    assert storm_alerts.cause_text(rain["wind"], rain["rain"], LIMITS) == "Heavy rain"


# --- Simulate weather -------------------------------------------------------------------------------------


def test_typhoon_alerts_only_test_users_with_demo_tag(fakes):
    answer = simulate(demo.TYPHOON)
    assert answer["level"] == "Storm" and answer["test_users"] == 2
    assert {row["user_id"] for row in fakes.pushed} == {"test-with-crop", "test-no-crop"}  # not the real farmer
    by_user = {row["user_id"]: row for row in fakes.pushed}
    assert by_user["test-with-crop"]["notification_type"] == "storm alert"
    assert by_user["test-with-crop"]["message"].startswith("[DEMO] Storm alert in City of Talisay.")
    assert by_user["test-no-crop"]["notification_type"] == "storm advisory"
    assert by_user["test-no-crop"]["message"].startswith("[DEMO] Storm expected in City of Talisay.")
    texts = fakes.texts()
    assert len(texts) == 2 and all(t.startswith("[DEMO] SAKA:") and t.endswith("Reply STOP to stop") and len(t) <= 160 for t in texts)
    assert {row["phone_number"] for row in fakes.sms.rows} == {"+639170000000", "+639170000001"}


def test_same_storm_again_sends_nothing_then_clear_sends_all_clear(fakes):
    simulate(demo.TYPHOON)
    fakes.pushed.clear()
    fakes.sms.rows.clear()
    again = simulate(demo.HEAVY_RAIN)
    assert again["result"] == "storm continues" and fakes.pushed == [] and fakes.sms.rows == []
    cleared = simulate(demo.CLEAR_SKY)
    assert cleared["level"] == "Clear" and cleared["result"].startswith("all-clear")
    assert all(row["message"] == "[DEMO] The weather in City of Talisay is back to normal." for row in fakes.pushed)
    assert len(fakes.pushed) == 2
    assert all(t.startswith("[DEMO] SAKA: The weather in City of Talisay is back to normal.") for t in fakes.texts())


def test_clear_from_clear_sends_nothing(fakes):
    answer = simulate(demo.CLEAR_SKY)
    assert answer["result"] == "clear" and fakes.pushed == []


def test_simulated_forecast_is_used_by_checks_until_reset(fakes):
    simulate(demo.TYPHOON)
    forecast = weather_data.get_forecast(TALISAY["psgc_code"])
    assert forecast.simulated is True
    assert client.get("/demo/status").json()["simulations"] == [{"psgc_code": TALISAY["psgc_code"], "scenario": "typhoon", "level": "Storm"}]
    assert client.post("/demo/reset").status_code == 200
    assert weather_data.simulated_forecast(TALISAY["psgc_code"]) is None
    assert client.get("/demo/status").json()["simulations"] == []


def test_real_jobs_never_use_the_simulated_forecast(fakes, monkeypatch):
    simulate(demo.TYPHOON)
    real = weather_data.Forecast(psgc_code=TALISAY["psgc_code"], retrieved_at=NOW, hourly_wind=[5.0] * 168,
                                 hourly_rain=[0.0] * 168, hourly_temperature=[27.0] * 168)
    monkeypatch.setattr(weather_data.weather_forecasts, "latest", lambda code: None)
    monkeypatch.setattr(weather_data, "refresh", lambda code, saved=None: real)
    assert weather_data.get_forecast(TALISAY["psgc_code"], real_only=True) is real


def test_demo_check_results_go_only_to_test_subscribers(fakes):
    from business import sms_alerts

    sms_alerts.planting_check_copy("real-farmer", {"name_english": "Okra"}, "Not Recommended", demo=True)
    assert fakes.sms.rows == []
    sms_alerts.planting_check_copy("test-no-crop", {"name_english": "Okra"}, "Not Recommended", demo=True)
    assert fakes.texts() == ["[DEMO] SAKA: Planting check for Okra: Not Recommended. Reply STOP to stop"]


# --- Send seasonal notification now ------------------------------------------------------------------------


def test_season_alert_now_with_the_simulated_weather(fakes):
    simulate(demo.TYPHOON)
    fakes.pushed.clear()
    fakes.sms.rows.clear()
    answer = client.post("/demo/season", json={"month": 6}).json()
    assert answer["sent"] == 2 and answer["crops"] == ["Pechay"]
    assert {row["user_id"] for row in fakes.pushed} == {"test-with-crop", "test-no-crop"}
    assert all(row["message"] == "[DEMO] Planting season starts for Pechay. Wait before planting: a storm is forecast in the next 7 days."
               for row in fakes.pushed)
    assert all(t.startswith("[DEMO] SAKA: Planting season starts for Pechay. Wait before planting.") for t in fakes.texts())


def test_season_alert_now_for_a_month_without_crops(fakes):
    answer = client.post("/demo/season", json={"month": 2}).json()
    assert answer["sent"] == 0 and fakes.pushed == []
