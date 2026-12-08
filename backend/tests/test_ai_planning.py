"""AI Planning Assistant (UC8): the connector's fallback and answer checks, and the /plans routes.
The AI services are faked: these tests never call Qwen or Gemma."""

import json
from datetime import date, datetime

import httpx
import pytest
from fastapi.testclient import TestClient

import config
import main
from access import CurrentUser, get_current_user
from data import app_config, crops, planting_plans, usage_events, weather_forecasts
from services import ai_planning_connector as connector
from services import clock

NOW = datetime(2026, 12, 7, 9, 0, tzinfo=clock.MANILA)
TODAY = NOW.date()
FARMER = CurrentUser(user_id="farmer-1", role="farmer", admin_status=None, psgc_code="0730600000", language="English")
EGGPLANT = {
    "crop_id": 8, "name_english": "Eggplant", "name_cebuano": "Talong", "best_season": "Both",
    "days_to_harvest": 70, "is_hidden": False, "ideal_temp_min": 22, "ideal_temp_max": 32, "max_rainfall": 30,
}
CONFIG = {
    "storm_wind": 62, "storm_rain": 15, "storm_rain_hours": 2,
    "caution_wind": 39, "caution_rain": 7.5, "caution_rain_hours": 2, "planting_window_days": 7,
}
GOOD_ANSWER = json.dumps(
    {
        "summary": "Plant on Dec 9 after the light rain. Expect harvest in February.",
        "planting_date": "2026-12-09",
        "steps": [
            {"date": "2026-12-09", "title": "Plant seedlings", "detail": "Space them 60 cm apart."},
            {"date": "2026-12-07", "title": "Prepare the soil", "detail": "Loosen soil and mix in compost."},
            {"date": "2027-02-17", "title": "Harvest", "detail": "Pick shiny, firm fruits."},
        ],
    }
)


# --- Connector ----------------------------------------------------------------------------


def test_parse_plan_accepts_fenced_json_and_thinking_and_sorts_steps():
    text = "<think>let me think</think>\n```json\n" + GOOD_ANSWER + "\n```"
    plan = connector.parse_plan(text, TODAY)
    assert plan["planting_date"] == "2026-12-09"
    assert [step["title"] for step in plan["steps"]] == ["Prepare the soil", "Plant seedlings", "Harvest"]


def test_parse_plan_drops_gemma_thought_with_braces():
    text = "<thought>The shape is {summary, steps}.</thought>\n" + GOOD_ANSWER
    assert connector.parse_plan(text, TODAY)["planting_date"] == "2026-12-09"


@pytest.mark.parametrize(
    "answer",
    [
        "Sorry, I cannot help.",
        json.dumps({"summary": "", "planting_date": "2026-12-09", "steps": []}),
        json.dumps({**json.loads(GOOD_ANSWER), "planting_date": "2026-11-01"}),  # in the past
        json.dumps({**json.loads(GOOD_ANSWER), "planting_date": "2027-03-01"}),  # too far away
        json.dumps({**json.loads(GOOD_ANSWER), "steps": json.loads(GOOD_ANSWER)["steps"][:1]}),  # too few steps
    ],
)
def test_parse_plan_rejects_unusable_answers(answer):
    with pytest.raises(Exception):
        connector.parse_plan(answer, TODAY)


@pytest.fixture
def both_keys(monkeypatch):
    monkeypatch.setattr(config, "ALIBABA_API_KEY", "")
    monkeypatch.setattr(config, "OPENROUTER_API_KEY", "or-key")
    monkeypatch.setattr(config, "GOOGLE_AI_API_KEY", "google-key")


def test_qwen_is_tried_first(both_keys, monkeypatch):
    asked = []
    monkeypatch.setattr(connector, "ask", lambda service, prompt: asked.append(service.name) or GOOD_ANSWER)
    connector.generate_plan(EGGPLANT, TODAY, [], "Clear")
    assert asked == ["Qwen (OpenRouter)"]


def test_gemma_is_the_backup_when_qwen_hits_its_limit(both_keys, monkeypatch):
    asked = []

    def ask(service, prompt):
        asked.append(service.name)
        if service.name.startswith("Qwen"):
            request = httpx.Request("POST", service.url)
            raise httpx.HTTPStatusError("429", request=request, response=httpx.Response(429, request=request))
        return GOOD_ANSWER

    monkeypatch.setattr(connector, "ask", ask)
    plan = connector.generate_plan(EGGPLANT, TODAY, [], "Clear")
    assert asked == ["Qwen (OpenRouter)", "Gemma (Google AI Studio)"]
    assert plan["planting_date"] == "2026-12-09"


def test_gemma_is_the_backup_when_qwen_answers_badly(both_keys, monkeypatch):
    answers = {"Qwen (OpenRouter)": "not a plan", "Gemma (Google AI Studio)": GOOD_ANSWER}
    monkeypatch.setattr(connector, "ask", lambda service, prompt: answers[service.name])
    assert connector.generate_plan(EGGPLANT, TODAY, [], "Clear")["summary"]


def test_both_failing_raises_ai_unavailable(both_keys, monkeypatch):
    monkeypatch.setattr(connector, "ask", lambda service, prompt: (_ for _ in ()).throw(ConnectionError("offline")))
    with pytest.raises(connector.AiUnavailable):
        connector.generate_plan(EGGPLANT, TODAY, [], "Clear")


def test_alibaba_qwen_comes_first_when_it_has_a_key(monkeypatch):
    monkeypatch.setattr(config, "ALIBABA_API_KEY", "ali-key")
    monkeypatch.setattr(config, "OPENROUTER_API_KEY", "or-key")
    monkeypatch.setattr(config, "GOOGLE_AI_API_KEY", "google-key")
    assert [service.name for service in connector.services()] == [
        "Qwen (Alibaba Cloud)", "Qwen (OpenRouter)", "Gemma (Google AI Studio)"]


def test_service_without_a_key_is_skipped(monkeypatch):
    monkeypatch.setattr(config, "ALIBABA_API_KEY", "")
    monkeypatch.setattr(config, "OPENROUTER_API_KEY", "")
    monkeypatch.setattr(config, "GOOGLE_AI_API_KEY", "google-key")
    assert [service.name for service in connector.services()] == ["Gemma (Google AI Studio)"]


def test_prompt_has_crop_data_and_forecast():
    days = [{"date": "2026-12-07", "temp_min": 24, "temp_max": 31, "rain_total": 2.5, "wind_max": 20}]
    prompt = connector.build_prompt(EGGPLANT, TODAY, days, "Caution")
    for text in ["Eggplant", "Best season: Both", "70", "2026-12-07: 24-31 °C, rain 2.5 mm", "Caution"]:
        assert text in prompt


# --- /plans routes ------------------------------------------------------------------------


class Fakes:
    def __init__(self, monkeypatch):
        self.plans, self.events, self.deleted = {}, [], []
        self.answer = {"summary": "Plant soon.", "planting_date": "2026-12-09", "steps": []}
        self.ai_works = True
        monkeypatch.setattr(clock, "now", lambda: NOW)
        monkeypatch.setattr(clock, "today", lambda: TODAY)
        monkeypatch.setattr(app_config, "get_number", lambda key: CONFIG.get(key))
        monkeypatch.setattr(app_config, "get_numbers", lambda keys: {key: CONFIG.get(key) for key in keys})
        monkeypatch.setattr(crops, "get", lambda crop_id: {8: EGGPLANT, 9: {**EGGPLANT, "crop_id": 9, "is_hidden": True}}.get(crop_id))
        monkeypatch.setattr(
            weather_forecasts,
            "latest",
            lambda psgc: {
                "forecast_id": 1, "psgc_code": psgc, "retrieved_at": NOW.isoformat(), "source": "Open-Meteo",
                "hourly_wind": [10.0] * 168, "hourly_rain": [0.0] * 168, "hourly_temperature": [27.0] * 168,
            },
        )
        monkeypatch.setattr(connector, "generate_plan", self.generate)
        monkeypatch.setattr(planting_plans, "add", self.add)
        monkeypatch.setattr(planting_plans, "get", lambda plan_id: self.plans.get(plan_id))
        monkeypatch.setattr(planting_plans, "for_user", lambda user_id: [p for p in self.plans.values() if p["user_id"] == user_id])
        monkeypatch.setattr(planting_plans, "delete_for_crop", lambda user_id, crop_id: self.deleted.append((user_id, crop_id)))
        monkeypatch.setattr(usage_events, "add", lambda **event: self.events.append(event))

    def generate(self, crop, today, days, level):
        self.request = {"crop": crop, "days": days, "level": level}
        if not self.ai_works:
            raise connector.AiUnavailable()
        return self.answer

    def add(self, plan):
        row = {**plan, "plan_id": len(self.plans) + 1, "created_at": NOW.isoformat()}
        self.plans[row["plan_id"]] = {**row, "crops": {"name_english": "Eggplant", "name_cebuano": "Talong"}}
        return row


@pytest.fixture
def fakes(monkeypatch):
    main.app.dependency_overrides[get_current_user] = lambda: FARMER
    yield Fakes(monkeypatch)
    main.app.dependency_overrides.clear()


client = TestClient(main.app)


def test_generate_plan_saves_it_with_harvest_date_and_counts_it(fakes):
    response = client.post("/plans", json={"crop_id": 8})
    assert response.status_code == 200
    body = response.json()
    assert body["expected_harvest_date"] == "2027-02-17"  # 9 Dec + 70 days
    assert body["summary"] == "Plant soon."
    assert body["plan_language"] == "English"
    assert body["outdated"] is False
    assert fakes.deleted == [("farmer-1", 8)]  # "Generate New Plan" replaces the old plan
    assert fakes.events == [{"event_type": "planting plan", "crop_id": 8, "psgc_code": "0730600000", "search_text": None}]
    assert len(fakes.request["days"]) == 7 and fakes.request["level"] == "Clear"


def test_ai_failure_shows_try_again_and_saves_nothing(fakes):
    fakes.ai_works = False
    response = client.post("/plans", json={"crop_id": 8})
    assert response.status_code == 503
    assert response.json()["detail"]["message"] == "Plan could not be generated. Please try again."
    assert fakes.plans == {} and fakes.events == []


def test_hidden_crop_gets_no_plan(fakes):
    assert client.post("/plans", json={"crop_id": 9}).status_code == 404


def test_list_and_view_own_plans_only(fakes):
    client.post("/plans", json={"crop_id": 8})
    plans = client.get("/plans").json()
    assert [plan["name_english"] for plan in plans] == ["Eggplant"]
    assert client.get("/plans/1").json()["planting_date"] == date(2026, 12, 9).isoformat()
    fakes.plans[1]["user_id"] = "someone-else"
    assert client.get("/plans/1").status_code == 404
